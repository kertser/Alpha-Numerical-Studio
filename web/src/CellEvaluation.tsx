import { useEffect, useState } from 'react'
import { download, explain, type Client } from './api'
import type { FieldSource } from './scene'

type Point = { value: number; cell: number; xyz_m: number[] }
type Row = {
  expression: string
  unit: string
  integral_unit: string
  weighted_mean: number
  weighted_rms: number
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
  quantities: { symbol: string; label: string; unit: string }[]
  rows: Row[]
}

const format = (value: number) =>
  Number(value.toPrecision(7)).toLocaleString(undefined, { maximumSignificantDigits: 7 })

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
        className="scienceFields"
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
          <label>
            Insert quantity
            <select
              value=""
              onChange={(event) =>
                edit((text) => (text ? text + '\n' + event.target.value : event.target.value))
              }
            >
              <option value="">Select a cell field…</option>
              {report.quantities.map(({ symbol, label, unit }) => (
                <option key={symbol} value={symbol}>
                  {label} · {symbol} ({unit})
                </option>
              ))}
            </select>
          </label>
        )}
        <label>
          Expressions (one per line)
          <textarea
            value={draft}
            onChange={(event) => edit(event.target.value)}
            rows={3}
            spellCheck={false}
            autoComplete="off"
          />
        </label>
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
                <table>
                  <tbody>
                    <tr>
                      <th scope="row">Weighted mean</th>
                      <td>
                        {format(row.weighted_mean)} {row.unit}
                      </td>
                    </tr>
                    <tr>
                      <th scope="row">Weighted RMS</th>
                      <td>
                        {format(row.weighted_rms)} {row.unit}
                      </td>
                    </tr>
                    <tr>
                      <th scope="row">Integral</th>
                      <td>
                        {format(row.integral)} {row.integral_unit}
                      </td>
                    </tr>
                    {(['minimum', 'maximum'] as const).map((key) => (
                      <tr key={key}>
                        <th scope="row">{key === 'minimum' ? 'Minimum' : 'Maximum'}</th>
                        <td>
                          {format(row[key].value)} {row.unit} · Cell {row[key].cell} · (
                          {row[key].xyz_m.map(format).join(', ')}) m
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </details>
          ))}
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
