import { useEffect, useId, useLayoutEffect, useRef, useState, type MouseEvent } from 'react'
import { ChevronLeft, ChevronRight, X } from 'lucide-react'
import { download, explain, type Client, type Problem } from './api'
import { EngineeringDialog, EngineeringField, PropertyFacts } from './EngineeringForm'
import { chartScale } from './fieldCatalogue'
import { FaceProjection, MeshFaceInspector, projectFacePoint, type FaceGeometry,
  type FacePoint, type FaceView } from './MeshFaceInspector'
import type { FieldSource } from './scene'
import type { NativeFaceFilter, NativeMeshComparison } from './meshQuality'
import { describe } from './ScientificChart'
import './mesh-face-range.css'

type Bounds = [FacePoint, FacePoint]
type Face = { face: number; cells: number[]; value: number; vertices_m: (FacePoint | [number, number])[] }
type FacePopulation = {
  count: number
  total: number
  undefined: number
  cell_hash: string
  source: Pick<FieldSource, 'run' | 'revision' | 'artifact'>
}
type Report = FacePopulation & {
  page: number
  page_size: number
  planar: boolean
  bounds_m: Bounds
  selection_bounds_m?: Bounds
  faces: Face[]
  reference?: FacePopulation
  reference_issue?: Problem
}
type Range = { minimum: number; maximum: number | null; page: number }
type Target = { face: number; path: Path2D; depth: number }
const figureWidth = 800, figureHeight = 350
const faceName = (id: number) => 'Face ' + (id + 1).toLocaleString()

function corners([low, high]: Bounds, planar: boolean) {
  const zs = planar ? [0] : [low[2], high[2]]
  return zs.flatMap(z => [low[1], high[1]].flatMap(y =>
    [low[0], high[0]].map((x): FacePoint => [x, y, z])))
}

function MeshFaceMap({ report, view, fit, active, choose, name }: {
  report: Report; view: FaceView; fit: boolean; active: number; choose: (face: number) => void; name: string
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const targets = useRef<Target[]>([])
  useLayoutEffect(() => {
    const node = canvas.current
    const context = node?.getContext('2d')
    const focusedBounds = fit ? report.selection_bounds_m : report.bounds_m
    if (!node || !context || !focusedBounds) return
    const dpr = Math.max(1, Math.min(3, window.devicePixelRatio))
    node.width = figureWidth * dpr
    node.height = figureHeight * dpr
    context.scale(dpr, dpr)
    const styles = getComputedStyle(node)
    const colour = (name: string) => styles.getPropertyValue(name).trim()
    const bounding = corners(focusedBounds, report.planar).map(point => projectFacePoint(point, view))
    const [lowX, lowY] = [0, 1].map(axis => Math.min(...bounding.map(point => point[axis])))
    const [highX, highY] = [0, 1].map(axis => Math.max(...bounding.map(point => point[axis])))
    const scale = Math.min((figureWidth-96) / (highX-lowX), (figureHeight-90) / (highY-lowY))
    if (!Number.isFinite(scale)) return
    const plot = ([x,y]: FacePoint): [number, number] =>
      [figureWidth / 2 + (x-(lowX+highX)/2)*scale, (figureHeight-20)/2 - (y-(lowY+highY)/2)*scale]

    const bounds = corners(report.bounds_m, report.planar).map(point => plot(projectFacePoint(point, view)))
    context.strokeStyle = colour('--control-stroke')
    context.setLineDash([5,5])
    context.beginPath()
    bounds.forEach((point, index) => {
      for (const mask of [1,2,4]) {
        const opposite = index | mask
        if (opposite > index && opposite < bounds.length) {
          context.moveTo(...point)
          context.lineTo(...bounds[opposite])
        }
      }
    })
    context.stroke()
    context.setLineDash([])
    targets.current = report.faces.map(face => {
      const vertices = face.vertices_m.map(([x,y,z]) => projectFacePoint([x,y,z ?? 0], view))
      const path = new Path2D()
      path.moveTo(...plot(vertices[0]))
      for (const vertex of vertices.slice(1)) path.lineTo(...plot(vertex))
      if (!report.planar) path.closePath()
      return { face: face.face, path, depth: vertices.reduce((sum, point) => sum+point[2], 0) / vertices.length }
    }).sort((a,b) => a.depth-b.depth)
    context.fillStyle = colour('--input-ink')
    context.strokeStyle = colour('--input-ink')
    context.lineWidth = report.planar ? 2.2 : 1.25
    for (const { path } of targets.current) {
      if (!report.planar) {
        context.globalAlpha = .23
        context.fill(path)
      }
      context.globalAlpha = .72
      context.stroke(path)
    }
    const selection = targets.current.find(target => target.face === active)
    context.globalAlpha = 1
    if (selection) {
      context.strokeStyle = colour('--warning-ink')
      context.lineWidth = 3
      context.stroke(selection.path)
    }

    const span = Math.min(120 / scale, Math.max(highX-lowX, highY-lowY) * .3)
    const base = 10 ** Math.floor(Math.log10(span))
    const length = base * Math.max(1, Math.floor(span / base))
    const [unit, factor] = chartScale('m', length)
    const label = describe(length*factor) + ' ' + unit
    context.lineWidth = 1.6
    context.strokeStyle = context.fillStyle = colour('--text')
    context.beginPath()
    context.moveTo(24, figureHeight-34)
    context.lineTo(24, figureHeight-42)
    context.lineTo(24 + length*scale, figureHeight-42)
    context.lineTo(24 + length*scale, figureHeight-34)
    context.stroke()
    context.font = '15px system-ui, sans-serif'
    context.fillText(label, 24, figureHeight-13)
  }, [active, fit, report, view])

  function pick(event: MouseEvent<HTMLCanvasElement>) {
    const node = event.currentTarget
    const box = node.getBoundingClientRect()
    const context = node.getContext('2d')
    if (!context) return
    const x = (event.clientX-box.left) * node.width / box.width
    const y = (event.clientY-box.top) * node.height / box.height
    context.save()
    context.lineWidth = 6
    const hit = targets.current.findLast(({ path }) =>
      context.isPointInPath(path,x,y) || context.isPointInStroke(path,x,y))
    context.restore()
    if (hit) choose(hit.face)
  }
  return <figure className="mesh-face-map">
    <canvas ref={canvas} role="img" aria-label={name + ' map of isolated faces'} onClick={pick} />
    <figcaption><span>Faces in range</span><span>Selected face</span><span>Mesh bounds</span></figcaption>
  </figure>
}

export function MeshFaceRange({ client, source, name, unit, metric, boundary, initial, comparison, close }: {
  client: Client
  source: Pick<FieldSource, 'run' | 'revision' | 'artifact'>
  name: string
  unit: string
  metric: 'angle' | 'skewness'
  boundary: boolean
  initial: number
  comparison?: NativeMeshComparison
  close: () => void
}) {
  const id = useId()
  const dialog = useRef<HTMLDialogElement>(null)
  const inspectButton = useRef<HTMLButtonElement>(null)
  const region = boundary ? 'boundary' : 'internal'
  const pinned = comparison?.reference
  const compatible = pinned && pinned.topology === comparison?.current.topology && pinned.component === comparison.current.component
  const filter = compatible && pinned.filter?.region === region && pinned.filter.metric === metric ? pinned.filter : undefined
  const [range, setRange] = useState<Range>({ minimum: filter?.minimum ?? initial, maximum: filter?.maximum ?? null, page: 0 })
  const [minimum, setMinimum] = useState(String(range.minimum))
  const [maximum, setMaximum] = useState(range.maximum === null ? '' : String(range.maximum))
  const [result, setResult] = useState<{ report: Report; range: Range }>()
  const [view, setView] = useState<FaceView>('iso')
  const [active, select] = useState<number>()
  const [fit, setFit] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  const [requested, inspect] = useState<number>()
  const [geometry, setGeometry] = useState<FaceGeometry>()
  const { run, revision, artifact } = source
  const reference = compatible && pinned.run !== run ? pinned : undefined
  const { run: comparisonRun, artifact: comparisonArtifact, revision: comparisonRevision } = reference ?? {}
  useEffect(() => { dialog.current?.showModal() }, [])
  useEffect(() => {
    const abort = new AbortController()
    setBusy(true)
    client.query<Report>({ op: 'mesh-face-range', run, revision, artifact, region, metric, ...range,
      reference: comparisonRun && comparisonArtifact && comparisonRevision
        ? { run: comparisonRun, artifact: comparisonArtifact, revision: comparisonRevision } : undefined }, abort.signal)
      .then(report => {
        if (abort.signal.aborted) return
        setResult({ report, range })
        select(report.faces[0]?.face)
      })
      .catch(reason => { if (!abort.signal.aborted) setError(explain(reason)) })
      .finally(() => { if (!abort.signal.aborted) setBusy(false) })
    return () => abort.abort()
  }, [client, run, revision, artifact, region, metric, range, comparisonRun, comparisonArtifact, comparisonRevision])

  useEffect(() => {
    if (requested === undefined || !result) return
    const abort = new AbortController()
    client.query<{ geometry: FaceGeometry }>({ op: 'mesh-face-range', run, revision, artifact, region, metric,
      ...result.range, inspect: requested }, abort.signal)
      .then(value => { if (!abort.signal.aborted) setGeometry(value.geometry) })
      .catch(reason => {
        if (abort.signal.aborted) return
        setError(explain(reason))
        inspect(undefined)
      })
    return () => abort.abort()
  }, [client, run, revision, artifact, region, metric, result, requested])

  function dismiss() {
    dialog.current?.close()
    close()
  }
  const report = result?.report
  const chosen = report?.faces.find(face => face.face === active)
  const chosenView = report?.planar ? 'xy' : view
  const first = report ? report.page * report.page_size : 0
  const last = first + (report?.faces.length ?? 0)
  const pin = (address: NativeMeshComparison['current'], applied: Range) => comparison?.pin({
    ...address, filter: { region, metric, minimum: applied.minimum, maximum: applied.maximum } satisfies NativeFaceFilter,
  })

  function exportComparison() {
    if (!result || !report?.reference) return
    const headings = 'role,run,revision,artifact,cell_sha256,region,metric,minimum,maximum,total,undefined,selected'
    const rows = [report, report.reference].map((row,i) => [i ? 'reference' : 'displayed', row.source.run,
      row.source.revision, row.source.artifact, row.cell_hash, region, metric, result.range.minimum,
      result.range.maximum, row.total, row.undefined, row.count].join(','))
    download(new Blob([headings, '\r\n', rows.join('\r\n'), '\r\n'], {type:'text/csv'}),
      run+'-face-range-comparison.csv')
  }
  return <EngineeringDialog ref={dialog} aria-labelledby={id} className="mesh-face-range"
    onCancel={event => { event.preventDefault(); dismiss() }}>
    <header className="property-header">
      <h2 id={id}>Isolate {region} faces · {name}</h2>
      <button type="button" onClick={dismiss} aria-label="Close face range"><X /></button>
    </header>
    <div className="engineering-form">
      <form className="face-range-controls" onSubmit={event => {
        event.preventDefault()
        const low = Number(minimum)
        const high = maximum === '' ? null : Number(maximum)
        if (!Number.isFinite(low) || low < 0 || high !== null && (!Number.isFinite(high) || high < low)) {
          setError('Enter an upper bound greater than or equal to the lower bound.')
          return
        }
        setError('')
        const next = { minimum: low, maximum: high, page: 0 }
        if (compatible) pin(pinned, next)
        setRange(next)
      }}>
        <EngineeringField label={'Minimum' + (unit ? ' ('+unit+')' : '')}>
          <input type="number" min="0" step="any" required value={minimum}
            onChange={event => setMinimum(event.target.value)} />
        </EngineeringField>
        <EngineeringField label={'Maximum' + (unit ? ' ('+unit+')' : '')} hint="Leave empty for no upper bound.">
          <input type="number" min="0" step="any" value={maximum}
            onChange={event => setMaximum(event.target.value)} />
        </EngineeringField>
        <button type="submit" disabled={busy || requested !== undefined}>Apply range</button>
      </form>
      <p role="status">{busy ? 'Reading archived faces…' : requested !== undefined && !geometry ? 'Reading face geometry…' : report
        ? report.count.toLocaleString() + ' of '+report.total.toLocaleString()+' faces · ' +
          report.undefined.toLocaleString()+' undefined outside the selection'
        : ''}</p>
      {error && <p role="alert">{error}</p>}
      {report && result && <small>Inclusive range {describe(result.range.minimum)+unit} to {
        (result.range.maximum === null ? 'unbounded' : describe(result.range.maximum)+unit)}
        {' · Mesh r'+revision+' · '+run.slice(0,8)}</small>}
      {comparison && <section className="face-range-comparison" aria-label="Native mesh comparison">
        <div className="face-range-actions">
          <button type="button" disabled={busy || !result || requested !== undefined}
            onClick={() => result && pin(comparison.current, result.range)}>
            {pinned?.run === run ? 'Update sizing reference' : pinned ? 'Replace sizing reference' : 'Use as sizing reference'}
          </button>
          {pinned && <button type="button" onClick={() => comparison.pin()}>Clear reference</button>}
          {!!report?.reference && <button type="button" disabled={busy} onClick={exportComparison}>Export range comparison CSV</button>}
        </div>
        {pinned && <small>Sizing reference · Mesh r{pinned.revision} · {pinned.run.slice(0,8)}
          {!compatible && ' · Choose a mesh with the same CAD component and topology.'}</small>}
        {report?.reference_issue && <p role="status">{['analysis-source-unavailable','analysis-source-changed']
          .includes(report.reference_issue.error) ? 'Check the reference mesh and its archived revision.' : explain(report.reference_issue)}</p>}
        {report?.reference && <FaceComparison displayed={report} reference={report.reference} />}
      </section>}
      {report?.faces.length && chosen ? <>
        <div className="face-range-controls">
          {!report.planar && <FaceProjection view={view} choose={setView} />}
          <EngineeringField label="View extent">
            <select value={fit ? 'range' : 'mesh'} onChange={event => setFit(event.target.value === 'range')}>
              <option value="mesh">Whole mesh</option><option value="range">Faces in range</option>
            </select>
          </EngineeringField>
        </div>
        <MeshFaceMap report={report} view={chosenView} fit={fit} active={chosen.face} name={name}
          choose={face => { if (requested === undefined) select(face) }} />
        <div className="face-range-controls">
          <EngineeringField label="Selected face" hint="Choose from this page or pick a face on the map.">
            <select value={chosen.face} disabled={requested !== undefined}
              onChange={event => select(Number(event.target.value))}>
              {report.faces.map(face => <option key={face.face} value={face.face}>
                {faceName(face.face)} · {describe(face.value)+unit}
              </option>)}
            </select>
          </EngineeringField>
          <button ref={inspectButton} type="button" onClick={() => { setError(''); inspect(chosen.face) }}
            disabled={busy || requested !== undefined}>Inspect selected face…</button>
        </div>
        <PropertyFacts rows={[['Adjacent cells', chosen.cells.join(' · ')]]} />
        {report.count > report.page_size && <div className="face-range-pages">
          <button type="button" aria-label="Previous face page" disabled={busy || !first || requested !== undefined}
            onClick={() => { setError(''); setRange({ ...result!.range, page: report.page-1 }) }}><ChevronLeft /></button>
          <span>{(first+1).toLocaleString()}–{last.toLocaleString()} of {report.count.toLocaleString()} · Highest values first</span>
          <button type="button" aria-label="Next face page" disabled={busy || last >= report.count || requested !== undefined}
            onClick={() => { setError(''); setRange({ ...result!.range, page: report.page+1 }) }}><ChevronRight /></button>
        </div>}
      </> : report && <p>No faces fall within the selected range.</p>}
      {geometry && chosen && requested === chosen.face && <MeshFaceInspector geometry={geometry} name={name}
        value={describe(chosen.value)} unit={unit} run={run} revision={revision} face={requested}
        close={() => { setGeometry(undefined); inspect(undefined); requestAnimationFrame(() => inspectButton.current?.focus()) }} />}
    </div>
  </EngineeringDialog>
}

function FaceComparison({ displayed, reference }: { displayed: FacePopulation; reference: FacePopulation }) {
  const valid = (row: FacePopulation) => row.total-row.undefined
  const fraction = (row: FacePopulation) => valid(row) > 0 ? 100*row.count/valid(row) : null
  const count = (row: FacePopulation) => row.count.toLocaleString() + ' of ' + valid(row).toLocaleString() +
    ' valid faces' + (fraction(row) === null ? '' : ' · ' + describe(fraction(row)!) + '%')
  const before = fraction(reference), after = fraction(displayed)
  const difference = before === null || after === null ? null : after-before
  return <PropertyFacts rows={[
    ['Displayed mesh r'+displayed.source.revision, count(displayed)],
    ['Reference mesh r'+reference.source.revision, count(reference)],
    ...(difference === null ? [] : [['Change in selected share',
      (difference > 0 ? '+' : '')+describe(difference)+' percentage points'] as [string, string]]),
  ]} />
}
