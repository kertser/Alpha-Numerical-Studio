import { useEffect, useState } from 'react'
import { download, explain, type Client } from './api'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import type { FieldSource } from './scene'

type Point = { value: number; cell: number; xyz_m: number[] }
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
type Report = {
  source: FieldSource
  method: string
  count: number
  measure: number
  measure_unit: string
  quantities: { symbol: string; label: string; unit: string; formula?: string | null }[]
  quantile_method?: string
  rows: Row[]
}

const format = (value: number) =>
  Number(value.toPrecision(7)).toLocaleString(undefined, { maximumSignificantDigits: 7 })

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
  for (const [label, point] of [['Minimum', row.minimum], ['Maximum', row.maximum]] as const) {
    rows.push([label, `${quantity(point.value)} · Cell ${point.cell} · (${point.xyz_m.map(format).join(', ')}) m`])
  }
  return rows
}

export function CellEvaluation({ client, source }: { client: Client; source: FieldSource }) {
  const [open, show] = useState(false)
  const [draft, edit] = useState('speed\np')
  const [submitted, submit] = useState<string[]>([])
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
      <summary>Cell calculations</summary>
      <form
        className="engineering-form"
        onSubmit={(event) => {
          event.preventDefault()
          const expressions = draft
            .split('\n')
            .map((line) => line.trim())
            .filter(Boolean)
          if (!expressions.length || expressions.length > 8) return fail('Enter one to eight expressions.')
          deliver(undefined)
          submit(expressions)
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
                  {label} · {symbol} ({unit}){formula && ` · ${formula}`}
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
        <button type="submit" disabled={busy}>
          Evaluate cells
        </button>
      </form>
      {busy && <p role="status">Reading native cells…</p>}
      {error && <p role="alert">{error}</p>}
      {!!report?.rows.length && (
        <>
          <p>
            {report.method} · {report.count.toLocaleString()} cells · {format(report.measure)}{' '}
            {report.measure_unit}
          </p>
          {report.rows.map((row, i) => (
            <details key={i} open>
              <summary>{row.expression}</summary>
              {row.error ? (
                <p role="alert">{row.error}</p>
              ) : (
                <PropertyFacts rows={evaluationFacts(row)} />
              )}
            </details>
          ))}
          {report.quantile_method && <p>{report.quantile_method}.</p>}
          <button
            type="button"
            onClick={() =>
              download(
                new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }),
                'cell-calculations-' + source.run + '.json',
              )
            }
          >
            Export cell report
          </button>
        </>
      )}
    </details>
  )
}
