import { displayUnit } from './fieldCatalogue'
import { useEffect, useRef, useState } from 'react'
import { download, explain, type Client } from './api'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { BinnedChart } from './ScientificChart'
import { MeshFaceInspector, type FaceGeometry } from './MeshFaceInspector'
import { MeshFaceRange } from './MeshFaceRange'
import type { FieldSource } from './scene'
import type { AnalysisDraft } from './AnalysisWorkbench'
import type { CellReport } from './analysisReport'
import type { NativeMeshComparison } from './meshQuality'

type Point = { value: number; cell: number; xyz_m: number[] }
type Distribution = { edges: number[]; counts: number[] }
export type NativeMeshSource = Pick<FieldSource, 'run' | 'revision' | 'artifact'>
type FaceMetric = {
  undefined: number
  mean?: number
  maximum?: number
  p95?: number
  cells?: [number] | [number, number]
  xyz_m?: number[]
  histogram?: Distribution
  geometry?: FaceGeometry
}
type FaceQuality = {
  unavailable?: string
  count?: number
  angle?: FaceMetric
  skewness?: FaceMetric
}
type Row = {
  expression: string
  unit: string
  integral_unit: string
  weighted_mean: number
  weighted_rms: number
  weighted_standard_deviation?: number
  weighted_quantiles?: { fraction: number; value: number }[]
  integral: number
  minimum: Point
  maximum: Point
  error?: string
}
type Report = Omit<CellReport, 'rows'> & {
  count: number
  measure: number
  measure_unit: string
  quantities: { symbol: string; label: string; unit: string; formula?: string | null }[]
  gradient_method?: string
  quantile_method?: string
  mesh_quality?: {
    measure_range: [number, number]
    measure_basis: string
    check_mesh?: {
      method: string
      status: 'passed' | 'issues'
      nonorthogonality?: { maximum_deg: number; mean_deg: number }
      maximum_skewness?: number
    } | null
    edge_ratio: {
      minimum?: number
      median?: number
      p95?: number
      maximum?: number
      worst_cell?: number
      xyz_m?: number[]
      histogram?: Distribution
      undefined: number
    }
    internal_faces?: FaceQuality
    boundary_faces?: FaceQuality
  }
  rows: Row[]
}

const smallMeasure = new Intl.NumberFormat(undefined, {
  notation: 'scientific',
  maximumSignificantDigits: 6,
})
const format = (value: number) => value !== 0 && Math.abs(value) < 1e-4
  ? smallMeasure.format(value)
  : value.toLocaleString(undefined, { maximumSignificantDigits: 7 })
const measure = (value: number) => value > 0 && value < 1e-4 ? smallMeasure.format(value) : format(value)

function evaluationFacts(row: Row): [string, string][] {
  const quantity = (value: number) => `${format(value)} ${row.unit}`
  const rows: [string, string][] = [
    ['Weighted mean', quantity(row.weighted_mean)],
    ['Weighted RMS', quantity(row.weighted_rms)],
  ]
  if (row.weighted_standard_deviation !== undefined) {
    rows.push(['Weighted standard deviation', quantity(row.weighted_standard_deviation)])
  }
  for (const { fraction, value } of row.weighted_quantiles ?? []) {
    rows.push([`Weighted ${format(fraction * 100)}th percentile`, quantity(value)])
  }
  rows.push(['Cell-measure integral', `${format(row.integral)} ${row.integral_unit}`])
  for (const [label, point] of [
    ['Minimum', row.minimum],
    ['Maximum', row.maximum],
  ] as const) {
    rows.push([
      label,
      `${quantity(point.value)} · Cell ${point.cell} · (${point.xyz_m.map(format).join(', ')}) m`,
    ])
  }
  return rows
}

type MeshQualityReport = Pick<Report, 'measure_unit' | 'mesh_quality'> & { source: NativeMeshSource }

function CellMeshQuality({ client, report, comparison }: {
  client: Client; report: MeshQualityReport; comparison?: NativeMeshComparison
}) {
  if (!report.mesh_quality) return null
  const { measure_range, measure_basis, edge_ratio, check_mesh, internal_faces, boundary_faces } = report.mesh_quality
  const angle = check_mesh?.nonorthogonality
  const skewness = check_mesh?.maximum_skewness
  return (
    <>
      <p>Longest divided by shortest corner edge. Planar metrics use in-plane edges.</p>
      <PropertyFacts
        rows={[
          [
            'Cell measure',
            `${measure_range.map((value) => (value < 1e-4 ? smallMeasure.format(value) : format(value))).join(' to ')} ${report.measure_unit.replace('^2', '²').replace('^3', '³')} · ${measure_basis}`,
          ],
          [
            'Edge ratio range',
            edge_ratio.minimum === undefined
              ? 'Undefined'
              : `${format(edge_ratio.minimum)} to ${format(edge_ratio.maximum!)}`,
          ],
          [
            'Median / P95',
            edge_ratio.median === undefined
              ? ''
              : `${format(edge_ratio.median)} / ${format(edge_ratio.p95!)}`,
          ],
          [
            'Worst cell',
            edge_ratio.xyz_m
              ? `Cell ${edge_ratio.worst_cell} · (${edge_ratio.xyz_m.map(format).join(', ')}) m`
              : '',
          ],
          ['Undefined', String(edge_ratio.undefined)],
        ]}
      />
      {check_mesh ? (
        <PropertyFacts rows={[
          [check_mesh.method, check_mesh.status === 'passed' ? 'Mesh checks passed' : 'Issues reported'],
          ['Non-orthogonality', angle ? `${format(angle.maximum_deg)}° max · ${format(angle.mean_deg)}° mean` : ''],
          ['Maximum skewness', skewness == null ? '' : skewness > 0 && skewness < .001
            ? smallMeasure.format(skewness) : format(skewness)],
        ]} />
      ) : <small>OpenFOAM checkMesh diagnostics are unavailable for this archive.</small>}
      {edge_ratio.histogram && <MeshDistribution histogram={edge_ratio.histogram} name="Edge ratio" entity="cell" />}
      {internal_faces && <FaceSection client={client} faces={internal_faces} source={report.source} comparison={comparison} />}
      {boundary_faces && <FaceSection client={client} faces={boundary_faces} source={report.source} comparison={comparison} boundary />}
    </>
  )
}

function FaceSection({ client, faces, source, comparison, boundary = false }: {
  client: Client; faces: FaceQuality; source: NativeMeshSource; boundary?: boolean; comparison?: NativeMeshComparison
}) {
  const title = boundary ? 'Boundary face quality' : 'Internal face quality'
  return (
    <section aria-label={title}>
      <h4>{title}</h4>
      {faces.unavailable ? <small>{faces.unavailable}</small> : (
        <>
          <p>{format(faces.count!)} {boundary ? 'exterior faces' : 'shared faces'} from the archived cell connectivity.
            {boundary && faces.angle?.geometry?.planar && ' Empty extrusion caps are excluded.'}</p>
          {faces.angle && <FaceMeasure client={client} boundary={boundary} kind="angle"
            metric={faces.angle} unit="°" source={source} comparison={comparison}
            name={boundary ? 'Boundary alignment angle' : 'Non-orthogonality'}
            description={boundary
              ? 'Angle between the outward normal and the line from the cell centre to the face centre.'
              : 'Angle between the face normal and the line joining the two cell centres.'} />}
          {faces.skewness && <FaceMeasure client={client} boundary={boundary} kind="skewness"
            metric={faces.skewness} unit="" source={source} comparison={comparison}
            name={boundary ? 'Boundary skewness' : 'Skewness'}
            description={boundary
              ? 'Tangential offset of the projected cell centre from the face centre, normalized by the local face scale.'
              : 'Distance from the face centre to the cell centreline intersection, normalized by the local face scale.'} />}
        </>
      )}
    </section>
  )
}

function FaceMeasure({ client, metric, name, unit, description, source, boundary, kind, comparison }: {
  client: Client; metric: FaceMetric; name: string; unit: string; description: string; source: NativeMeshSource
  boundary: boolean; kind: 'angle' | 'skewness'
  comparison?: NativeMeshComparison
}) {
  const [inspecting, inspect] = useState(false)
  const [isolating, isolate] = useState(false)
  return (
    <details>
      <summary>{name}</summary>
      <p>{description}</p>
      <PropertyFacts rows={[
        ['Mean / P95 / max', metric.maximum == null ? '' :
          [metric.mean!, metric.p95!, metric.maximum].map((value) => measure(value) + unit).join(' / ')],
        ['Worst face', metric.cells && metric.xyz_m ?
          `${metric.cells.length === 1 ? 'Cell' : 'Cells'} ${metric.cells.join(' and ')} · (${metric.xyz_m.map(format).join(', ')}) m` : ''],
        ['Undefined', String(metric.undefined)],
      ]} />
      {metric.geometry && metric.maximum !== undefined && <div className="face-range-actions">
        <button type="button" onClick={() => inspect(true)}>Inspect worst face…</button>
        {metric.p95 !== undefined && <button type="button" onClick={() => isolate(true)}>Isolate face range…</button>}
      </div>}
      {inspecting && metric.geometry && metric.maximum !== undefined && (
        <MeshFaceInspector geometry={metric.geometry} name={name} value={measure(metric.maximum)} unit={unit}
          run={source.run} revision={source.revision} close={() => inspect(false)} />
      )}
      {isolating && metric.p95 !== undefined && <MeshFaceRange client={client} source={source} name={name}
        unit={unit} metric={kind} boundary={boundary} initial={metric.p95} comparison={comparison} close={() => isolate(false)} />}
      {metric.histogram && <MeshDistribution histogram={metric.histogram} name={name} entity="face" unit={unit} />}
    </details>
  )
}

function MeshDistribution({ histogram, name, entity, unit = '' }: {
  histogram: Distribution; name: string; entity: 'cell' | 'face'; unit?: string
}) {
  const [share, setShare] = useState(false)
  const { edges, counts } = histogram
  const total = counts.reduce((sum, count) => sum + count, 0)
  const countLabel = entity === 'cell' ? 'Cell count' : 'Face count'
  const shareLabel = `Share of valid ${entity}s`
  const axis = share ? shareLabel : countLabel
  const histogramLabel = entity === 'cell' ? 'Cell edge ratio' : name
  const amount = (count: number) => share ? format(100 * count / total) + '%' : format(count)
  return (
    <details>
      <summary>{name} distribution</summary>
      <EngineeringField label="Vertical scale">
        <select value={share ? 'share' : 'count'} onChange={(event) => setShare(event.target.value === 'share')}>
          <option value="count">{countLabel}</option>
          <option value="share">{shareLabel}</option>
        </select>
      </EngineeringField>
      <BinnedChart edges={edges} heights={counts} ordinate={axis} quantity={histogramLabel} edgeUnit={unit}
        caption={`${axis} · ${format(total)} valid ${entity}s`} formatEdge={value => measure(value) + unit} formatHeight={amount} />
    </details>
  )
}

export function NativeMeshDiagnostics({ client, source, comparison, review, closeReview }: {
  client: Client; source: NativeMeshSource; comparison?: NativeMeshComparison
  review: boolean; closeReview: () => void
}) {
  const [open, setOpen] = useState(false)
  const [report, setReport] = useState<MeshQualityReport>()
  const [error, setError] = useState('')
  const heading = useRef<HTMLElement>(null)
  const { run, artifact, revision } = source
  const reference = comparison?.reference
  const filter = review && reference?.topology === comparison?.current.topology &&
    reference?.component === comparison?.current.component ? reference?.filter : undefined
  useEffect(() => { if (filter) setOpen(true) }, [filter])
  useEffect(() => {
    if (!open || report) return
    const request = new AbortController()
    setError('')
    client.query<MeshQualityReport>({ op: 'cell-evaluation', run, artifact, revision }, request.signal)
      .then(result => { if (!request.signal.aborted) setReport(result) })
      .catch(reason => { if (!request.signal.aborted) setError(explain(reason)) })
    return () => request.abort()
  }, [client, open, report, run, artifact, revision])

  return <details open={open} onToggle={event => setOpen(event.currentTarget.open)}>
    <summary ref={heading}>Native mesh quality</summary>
    {open && !report && !error && <p role="status">Reading native mesh diagnostics…</p>}
    {error && <p role="alert">{error}</p>}
    {report && <>
      <CellMeshQuality client={client} report={report} comparison={comparison} />
      <button type="button" onClick={() => download(new Blob([JSON.stringify(report, null, 2)], {
        type: 'application/json',
      }), 'mesh-quality-' + source.run + '.json')}>Export mesh quality</button>
    </>}
    {filter && <MeshFaceRange client={client} source={source} metric={filter.metric} comparison={comparison}
      boundary={filter.region === 'boundary'} unit={filter.metric === 'angle' ? '°' : ''} initial={filter.minimum}
      name={filter.metric === 'angle' ? filter.region === 'boundary' ? 'Boundary alignment angle' : 'Non-orthogonality'
        : filter.region === 'boundary' ? 'Boundary skewness' : 'Skewness'}
      close={() => {
        closeReview()
        requestAnimationFrame(() => heading.current?.focus())
      }} />}
  </details>
}

export function CellEvaluation({
  client,
  source,
  activeFrame,
  qualityOnly = false,
  twoPhase = false,
  meshComparison,
  onAnalyze,
}: {
  client: Client
  source: FieldSource
  activeFrame?: { index: number; time: number; retained: boolean; archiveBudget: boolean }
  qualityOnly?: boolean
  twoPhase?: boolean
  meshComparison?: NativeMeshComparison
  onAnalyze?: (draft: AnalysisDraft) => void
}) {
  const [open, show] = useState(false)
  const [draft, edit] = useState(twoPhase ? 'alpha\nrho' : 'speed\np')
  const [submitted, submit] = useState<[] | [string, ...string[]]>([])
  const [firstExpression, ...otherExpressions] = submitted
  const expressions = draft.split('\n').map(line => line.trim()).filter(Boolean)
  const stale = expressions.join('\n') !== submitted.join('\n')
  const [result, deliver] = useState<Report>()
  const [error, fail] = useState('')
  const [busy, loading] = useState(false)
  const frame = activeFrame?.retained ? activeFrame.index : undefined
  const report = result?.source.quantity.frame === (frame ?? source.quantity.frame) ? result : undefined
  const frames = report?.archived_frames ?? []
  const analysisSource = { run: source.run, revision: source.revision, artifact: source.artifact }
  useEffect(() => {
    if (!open) return
    const cancel = new AbortController()
    loading(true)
    fail('')
    const query = () => client
      .query<Report>(
        {
          op: 'cell-evaluation',
          run: source.run,
          artifact: source.artifact,
          revision: source.revision,
          expressions: submitted,
          frame,
        },
        cancel.signal,
      )
      .then((result) => {
        if (!cancel.signal.aborted) deliver(result)
      })
      .catch((reason) => {
        if (!cancel.signal.aborted) fail(explain(reason))
      })
      .finally(() => {
        if (!cancel.signal.aborted) loading(false)
      })
    const deferred = window.setTimeout(query, frame === undefined ? 0 : 160)
    return () => {
      window.clearTimeout(deferred)
      cancel.abort()
    }
  }, [client, open, source.artifact, source.revision, source.run, submitted, frame])

  return (
    <details open={open} onToggle={(event) => show(event.currentTarget.open)}>
      <summary>{qualityOnly ? 'Native mesh quality' : 'Cell calculations'}</summary>
      {!qualityOnly && (
        <form
          className="engineering-form"
          onSubmit={(event) => {
            event.preventDefault()
            const [first, ...rest] = expressions
            if (!first || rest.length >= 8) return fail('Enter one to eight expressions.')
            deliver(undefined)
            submit([first, ...rest])
          }}
        >
          <p>
            All native cells ·{' '}
            {frame !== undefined && activeFrame ? `Saved time ${format(activeFrame.time)} s` :
              source.quantity.study === 'time' ? `Final saved time ${format(source.quantity.time_s)} s` : 'Stationary solution'}
          </p>
          {activeFrame && !activeFrame.retained && <p className="muted">
            Native cells at {format(activeFrame.time)} s are unavailable. {activeFrame.archiveBudget
              ? 'This run reached the archive budget for intermediate cell frames.' : 'This archive retains the final cell frame.'}
          </p>}
          {!!report?.quantities.length && (
            <EngineeringField label="Insert quantity">
              <select
                value=""
                onChange={(event) =>
                  edit((text) => (text ? text + '\n' + event.target.value : event.target.value))
                }
              >
                <option value="">Select a cell field…</option>
                {report.quantities.map(({ symbol, label, unit, formula }) => (
                  <option key={symbol} value={symbol}>
                    {label} · {symbol} ({displayUnit(unit)}){formula && ` · ${formula}`}
                  </option>
                ))}
              </select>
            </EngineeringField>
          )}
          <EngineeringField label="Expressions" hint="Enter one expression per line.">
            <textarea
              value={draft}
              onChange={(event) => edit(event.target.value)}
              rows={3}
              spellCheck={false}
              autoComplete="off"
            />
          </EngineeringField>
          {report?.gradient_method && <details><summary>Velocity gradient method</summary>
            <p>{report.gradient_method}</p></details>}
          <button type="submit" disabled={busy}>
            Evaluate cells
          </button>
          {onAnalyze && frames.length > 1 && <button type="button" onClick={() => onAnalyze({
            title: twoPhase ? 'Liquid fraction over time' : 'Native cell time statistics', evaluateOnOpen: true,
            spec: { kind: 'cells', source: analysisSource, expressions: [twoPhase ? 'alpha' : 'speed'],
              window: { first: frames[0].frame, last: frames.at(-1)!.frame, statistic: 'mean' },
              view: { normal: 2, percent: 50, palette: 'Viridis', index: 0, edges: false } },
          })}>Cell time statistics…</button>}
        </form>
      )}
      {busy && <p role="status">Reading native cells…</p>}
      {error && <p role="alert">{error}</p>}
      {report?.mesh_quality?.edge_ratio.worst_cell != null && onAnalyze &&
        <button type="button" onClick={() => onAnalyze({
          title: 'Mesh quality · edge ratio',
          spec: { kind: 'cells', source: analysisSource, frame,
            expressions: ['edge_ratio', 'cell_measure'],
            view: { normal: 2, percent: 50, palette: 'Viridis', index: 0, edges: true,
              through_cell: report.mesh_quality!.edge_ratio.worst_cell } },
        })}>Locate worst edge ratio</button>}
      {report?.mesh_quality &&
        (qualityOnly ? (
          <CellMeshQuality client={client} report={report} comparison={meshComparison} />
        ) : (
          <details>
            <summary>Cell mesh quality</summary>
            <CellMeshQuality client={client} report={report} comparison={meshComparison} />
          </details>
        ))}
      {!qualityOnly && stale && !!report?.rows.length && <p>Evaluate to update these results.</p>}
      {!!report && (qualityOnly || !busy && !stale && !!report.rows.length) && (
        <>
          {!qualityOnly && (
            <p>
              {report.method} · {report.count.toLocaleString()} cells · {format(report.measure)}{' '}
              {report.measure_unit}
            </p>
          )}
          {!qualityOnly && onAnalyze && firstExpression && report.rows.some(r => !r.error) && <div className="engineering-actions">
            <button type="button" onClick={() => onAnalyze({
              title: 'OpenFOAM cell map',
              spec: { kind: 'cells', source: analysisSource, frame,
                expressions: [firstExpression, ...otherExpressions],
                view: { normal: 2, percent: 50, palette: 'Viridis', index: report.rows.findIndex(r => !r.error), edges: false } },
            })}>Map in Analysis</button>
            <button type="button" onClick={() => onAnalyze({
              title: 'OpenFOAM cell distribution', evaluateOnOpen: true,
              spec: { kind: 'cells', source: analysisSource, frame,
                expressions: [firstExpression, ...otherExpressions],
                distribution: { index: report.rows.findIndex(r => !r.error), bins: 16 } },
            })}>Distribution in Analysis</button>
          </div>}
          {report.rows.map((row, i) => (
            <details key={i} open>
              <summary>{row.expression}</summary>
              {row.error ? <p role="alert">{row.error}</p> : <PropertyFacts rows={evaluationFacts(row)} />}
            </details>
          ))}
          {!qualityOnly && report.quantile_method && <p>{report.quantile_method}.</p>}
          {!qualityOnly && onAnalyze && firstExpression && <button type="button" onClick={() => onAnalyze({
            title: 'OpenFOAM cell calculations',
            spec: { kind: 'cells', source: analysisSource, frame,
              expressions: [firstExpression, ...otherExpressions] },
            report: { kind: 'cells', cells: report },
          })}>Open in Analysis</button>}
          <button
            type="button"
            onClick={() =>
              download(
                new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }),
                (qualityOnly ? 'mesh-quality-' : 'cell-calculations-') + source.run + '.json',
              )
            }
          >
            {qualityOnly ? 'Export mesh quality' : 'Export cell report'}
          </button>
        </>
      )}
    </details>
  )
}
