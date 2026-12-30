import { displayUnit } from './fieldCatalogue'
import { useEffect, useState } from 'react'
import { download, explain, type Client } from './api'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import type { FieldSource } from './scene'
import type { AnalysisDraft } from './AnalysisWorkbench'
import type { CellReport } from './analysisReport'

type Point = { value: number; cell: number; xyz_m: number[] }
type Distribution = { edges: number[]; counts: number[] }
type FaceMetric = {
  undefined: number
  mean?: number
  maximum?: number
  p95?: number
  cells?: [number] | [number, number]
  xyz_m?: number[]
  histogram?: Distribution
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

const format = (value: number) =>
  Number(value.toPrecision(7)).toLocaleString(undefined, { maximumSignificantDigits: 7 })
const smallMeasure = new Intl.NumberFormat(undefined, {
  notation: 'scientific',
  maximumSignificantDigits: 6,
})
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

function CellMeshQuality({ report }: { report: Report }) {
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
      {internal_faces && <FaceSection faces={internal_faces} />}
      {boundary_faces && <FaceSection faces={boundary_faces} boundary />}
    </>
  )
}

function FaceSection({ faces, boundary = false }: { faces: FaceQuality; boundary?: boolean }) {
  const title = boundary ? 'Boundary face quality' : 'Internal face quality'
  return (
    <section aria-label={title}>
      <h4>{title}</h4>
      {faces.unavailable ? <small>{faces.unavailable}</small> : (
        <>
          <p>{format(faces.count!)} {boundary ? 'exterior faces, excluding empty extrusion caps' : 'shared faces'} from the archived cell connectivity.</p>
          {faces.angle && <FaceMeasure metric={faces.angle} unit="°"
            name={boundary ? 'Boundary alignment angle' : 'Non-orthogonality'}
            description={boundary
              ? 'Angle between the outward normal and the line from the cell centre to the face centre.'
              : 'Angle between the face normal and the line joining the two cell centres.'} />}
          {faces.skewness && <FaceMeasure metric={faces.skewness} unit=""
            name={boundary ? 'Boundary skewness' : 'Skewness'}
            description={boundary
              ? 'Tangential offset of the projected cell centre from the face centre, normalized by the local face scale.'
              : 'Distance from the face centre to the cell centreline intersection, normalized by the local face scale.'} />}
        </>
      )}
    </section>
  )
}

function FaceMeasure({ metric, name, unit, description }: {
  metric: FaceMetric; name: string; unit: string; description: string
}) {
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
      {metric.histogram && <MeshDistribution histogram={metric.histogram} name={name} entity="face" unit={unit} />}
    </details>
  )
}

function MeshDistribution({ histogram, name, entity, unit = '' }: {
  histogram: Distribution; name: string; entity: 'cell' | 'face'; unit?: string
}) {
  const [share, setShare] = useState(false)
  const { edges, counts } = histogram
  const maximum = Math.max(...counts)
  const total = counts.reduce((sum, count) => sum + count, 0)
  const width = 204 / counts.length
  const countLabel = entity === 'cell' ? 'Cell count' : 'Face count'
  const shareLabel = `Share of valid ${entity}s`
  const axis = share ? shareLabel : countLabel
  const histogramLabel = entity === 'cell' ? 'Cell edge ratio' : name
  const amount = (count: number) => share ? format(100 * count / total) + '%' : format(count)
  const edge = (index: number) => measure(edges[index]) + unit
  const uniform = counts.length === 1
  return (
    <details>
      <summary>{name} distribution</summary>
      <EngineeringField label="Vertical scale">
        <select value={share ? 'share' : 'count'} onChange={(event) => setShare(event.target.value === 'share')}>
          <option value="count">{countLabel}</option>
          <option value="share">{shareLabel}</option>
        </select>
      </EngineeringField>
      <figure className="profile-chart">
        <figcaption>{axis} · {format(total)} valid {entity}s</figcaption>
        <svg viewBox="0 0 270 124" role="img" aria-label={`${histogramLabel} histogram. ${axis} by ${name.toLowerCase()}.`}>
          <path d="M54 17 V98 H258" fill="none" stroke="var(--stroke)" />
          <text textAnchor="end" x="50" y="21" fill="var(--muted)" fontSize="11">{amount(maximum)}</text>
          <text textAnchor="end" x="50" y="102" fill="var(--muted)" fontSize="11">0</text>
          {counts.map((count, index) => (
            <rect key={index} x={54 + index * width + 1} y={98 - 78 * count / maximum}
              width={width - 2} height={78 * count / maximum} fill="var(--chart-ink)">
              <title>{edge(index)}–{edge(index + 1)} · {amount(count)}</title>
            </rect>
          ))}
          {uniform ? (
            <text textAnchor="middle" x="156" y="115" fill="var(--muted)" fontSize="11">
              {edges[0] !== edges[1] && '≈'}{edge(0)}
            </text>
          ) : (
            <>
              <text x="54" y="115" fill="var(--muted)" fontSize="11">{edge(0)}</text>
              <text textAnchor="end" x="258" y="115" fill="var(--muted)" fontSize="11">{edge(counts.length)}</text>
            </>
          )}
        </svg>
      </figure>
      <details>
        <summary>Bin values</summary>
        <div className="analysis-table">
          <table>
            <thead><tr><th scope="col">Minimum</th><th scope="col">Maximum</th><th scope="col">{axis}</th></tr></thead>
            <tbody>{counts.map((count, index) => <tr key={index}>
              <td>{edges[index]}{unit}</td><td>{edges[index + 1]}{unit}</td><td>{amount(count)}</td>
            </tr>)}</tbody>
          </table>
        </div>
      </details>
    </details>
  )
}

export function CellEvaluation({
  client,
  source,
  qualityOnly = false,
  onAnalyze,
}: {
  client: Client
  source: FieldSource
  qualityOnly?: boolean
  onAnalyze?: (draft: AnalysisDraft) => void
}) {
  const [open, show] = useState(false)
  const [draft, edit] = useState('speed\np')
  const [submitted, submit] = useState<[] | [string, ...string[]]>([])
  const [firstExpression, ...otherExpressions] = submitted
  const expressions = draft.split('\n').map(line => line.trim()).filter(Boolean)
  const stale = expressions.join('\n') !== submitted.join('\n')
  const [report, deliver] = useState<Report>()
  const [error, fail] = useState('')
  const [busy, loading] = useState(false)
  useEffect(() => {
    if (!open) return
    const cancel = new AbortController()
    loading(true)
    fail('')
    client
      .query<Report>(
        {
          op: 'cell-evaluation',
          run: source.run,
          artifact: source.artifact,
          revision: source.revision,
          expressions: submitted,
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
    return () => cancel.abort()
  }, [client, open, source.artifact, source.revision, source.run, submitted])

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
            {source.quantity.study === 'time'
              ? `Final saved time ${format(source.quantity.time_s)} s`
              : 'Stationary solution'}
          </p>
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
        </form>
      )}
      {busy && <p role="status">Reading native cells…</p>}
      {error && <p role="alert">{error}</p>}
      {report?.mesh_quality?.edge_ratio.worst_cell != null && onAnalyze &&
        <button type="button" onClick={() => onAnalyze({
          title: 'Mesh quality · edge ratio',
          spec: { kind: 'cells', source: { run: source.run, revision: source.revision, artifact: source.artifact },
            expressions: ['edge_ratio', 'cell_measure'],
            view: { normal: 2, percent: 50, palette: 'Viridis', index: 0, edges: true,
              through_cell: report.mesh_quality!.edge_ratio.worst_cell } },
        })}>Locate worst edge ratio</button>}
      {report?.mesh_quality &&
        (qualityOnly ? (
          <CellMeshQuality report={report} />
        ) : (
          <details>
            <summary>Cell mesh quality</summary>
            <CellMeshQuality report={report} />
          </details>
        ))}
      {!qualityOnly && stale && !!report?.rows.length && <p>Evaluate to update these results.</p>}
      {!!report && (qualityOnly || !stale && !!report.rows.length) && (
        <>
          {!qualityOnly && (
            <p>
              {report.method} · {report.count.toLocaleString()} cells · {format(report.measure)}{' '}
              {report.measure_unit}
            </p>
          )}
          {!qualityOnly && onAnalyze && firstExpression && report.rows.some(r => !r.error) &&
            <button type="button" onClick={() => onAnalyze({
              title: 'OpenFOAM cell map',
              spec: { kind: 'cells', source: { run: source.run, revision: source.revision, artifact: source.artifact },
                expressions: [firstExpression, ...otherExpressions],
                view: { normal: 2, percent: 50, palette: 'Viridis', index: report.rows.findIndex(r => !r.error), edges: false } },
            })}>Map in Analysis</button>}
          {report.rows.map((row, i) => (
            <details key={i} open>
              <summary>{row.expression}</summary>
              {row.error ? <p role="alert">{row.error}</p> : <PropertyFacts rows={evaluationFacts(row)} />}
            </details>
          ))}
          {!qualityOnly && report.quantile_method && <p>{report.quantile_method}.</p>}
          {!qualityOnly && onAnalyze && firstExpression && <button type="button" onClick={() => onAnalyze({
            title: 'OpenFOAM cell calculations',
            spec: { kind: 'cells', source: { run: source.run, revision: source.revision, artifact: source.artifact },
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
