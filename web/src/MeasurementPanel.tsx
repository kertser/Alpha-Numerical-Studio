import { useState } from 'react'
import type { CadBuild } from '../../experiments/p2/contracts'
import { download } from './api'
import { domainTable } from './measurements'
import { rawValue } from './numbers'

function useCopy() {
  const [message, set] = useState('')
  async function copy(text: string) {
    try {
      await navigator.clipboard.writeText(text)
      set('Copied')
    } catch {
      set('Clipboard unavailable. Select the text or export CSV.')
    }
  }
  return { copy, status: message && <small role="status">{message}</small> }
}

export function Identifier({ label, text }: { label: string; text: string }) {
  const { copy, status } = useCopy()
  return (
    <details className="sourceId">
      <summary>
        {label} · {text.slice(0, 8)}…
      </summary>
      <code>{text}</code> <button onClick={() => copy(text)}>Copy</button>
      {status}
    </details>
  )
}

export function DomainTable({ build: b, format }: { build: CadBuild; format: (n: number) => string }) {
  const [sort, order] = useState({ col: 0, direction: 1 })
  const [full, precision] = useState(false)
  const { copy, status } = useCopy()
  const power = b.dimension
  const unit = b.unit + (power === 3 ? '³' : '²')
  const columns = [
    'Domain',
    (power === 3 ? 'Volume' : 'Area') + ' · ' + unit,
    ...['X', 'Y', 'Z'].flatMap((a) => ['min', 'max'].map((k) => a + ' ' + k + ' · ' + b.unit)),
    'Boundaries',
  ]
  const rows = b.entities.domain.map((e) => ({
    id: e.number,
    values: [
      e.number,
      e.measure! / b.scale ** power,
      ...[0, 1, 2].flatMap((i) => [e.bounds[i], e.bounds[i + 3]]),
      e.down.join(', '),
    ],
  }))
  rows.sort((a, b) => {
    const x = a.values[sort.col],
      y = b.values[sort.col]
    return (
      sort.direction *
      (typeof x === 'number' ? x - Number(y) : x.localeCompare(String(y), undefined, { numeric: true }))
    )
  })
  const data = (sep: string) =>
    domainTable(
      b,
      rows.map((r) => r.id),
      sep,
    )
  return (
    <section className="nativeData">
      <h4>Native CAD domains</h4>
      <div className="row wrap">
        <label>
          <input type="checkbox" checked={full} onChange={(e) => precision(e.target.checked)} /> Full
          precision
        </label>
        <button onClick={() => copy(data('\t'))}>Copy table</button>
        <button
          onClick={() =>
            download(new Blob([data(',')], { type: 'text/csv' }), 'domains-r' + b.revision + '.csv')
          }
        >
          Export CSV
        </button>
        {status}
      </div>
      <div className="scientificTable">
        <table>
          <thead>
            <tr>
              {columns.map((name, col) => (
                <th
                  key={name}
                  aria-sort={sort.col !== col ? 'none' : sort.direction === 1 ? 'ascending' : 'descending'}
                >
                  <button onClick={() => order({ col, direction: sort.col === col ? -sort.direction : 1 })}>
                    {name}
                    {col === sort.col ? (sort.direction === 1 ? ' ↑' : ' ↓') : ''}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                {row.values.map((x, i) => {
                  const raw = typeof x === 'number' ? rawValue(x) : x
                  return (
                    <td key={i}>
                      <button title={'Copy ' + columns[i] + ' · ' + raw} onClick={() => copy(raw)}>
                        {typeof x === 'number' && !full && i ? format(x) : raw}
                      </button>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <small>
        Select a cell to copy its unrounded value. Table exports include SI measures, geometry coordinates
        and native build identities.
      </small>
    </section>
  )
}
