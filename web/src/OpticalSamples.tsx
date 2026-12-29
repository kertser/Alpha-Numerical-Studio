import { useMemo, useState } from 'react'
import { download } from './api'
import { opticalSamples } from './optical'

type Samples = NonNullable<ReturnType<typeof opticalSamples>>
const label = (key: string) => (key === 'n' ? 'Refractive index n' : 'Extinction coefficient k')
const tick = (v: number) => Number(v.toPrecision(5))

export function OpticalSamples({ title, text }: { title: string; text: string }) {
  const samples = useMemo(() => opticalSamples(title, text), [title, text])
  if (samples) return <SpectrumChart samples={samples} unit="µm" />
  if (title.includes('formula')) {
    const [range] = text.split('\n')
    return (
      <p>
        {title} · {range}
      </p>
    )
  }
  const names: Record<string, string> = {
    n: 'Refractive index n',
    absorption: 'Absorption coefficient',
    scattering: 'Scattering coefficient',
    g: 'Scattering anisotropy g',
  }
  return (
    <p>
      {names[title] || title} ·{' '}
      {Number.isFinite(Number(text))
        ? text
        : 'Structured property. Use the original import file to inspect its definition.'}
    </p>
  )
}

export function SpectrumChart({
  samples,
  unit,
  modeled = false,
  property,
}: {
  samples: Samples
  unit: 'nm' | 'µm' | 'K'
  modeled?: boolean
  property?: { label: string; unit: string }
}) {
  const [column, choose] = useState(1)
  const [cursor, select] = useState(0)
  const [zoom, setZoom] = useState(1)
  const [start, pan] = useState(0)
  const [table, showTable] = useState(false)
  const [page, setPage] = useState(0)
  const [log, setLog] = useState(false)
  const { columns, rows } = samples
  const count = Math.min(rows.length, Math.max(2, Math.ceil(rows.length / zoom)))
  const first = Math.min(start, rows.length - count)
  const tablePage = Math.min(page, Math.ceil(count / 100) - 1)
  const index = Math.max(first, Math.min(first + count - 1, cursor))
  const row = rows[index]
  const logSupported = useMemo(() => rows.every((r) => r[column] > 0), [rows, column])
  const logAxis = log && logSupported
  const plot = useMemo(() => {
    const visible = rows.slice(first, first + count)
    const x = visible.map((r) => r[0])
    const y = visible.map((r) => (logAxis ? Math.log10(r[column]) : r[column]))
    const left = Math.min(...x),
      right = Math.max(...x)
    const low = Math.min(...y),
      high = Math.max(...y)
    const px = (v: number) => (left === right ? 228 : 78 + (300 * (v - left)) / (right - left))
    const py = (v: number) => (high === low ? 82 : 146 - (128 * (v - low)) / (high - low))
    return {
      visible,
      left,
      right,
      low,
      high,
      px,
      py,
      points: visible.map((r, i) => px(r[0]).toFixed(3) + ',' + py(y[i]).toFixed(3)).join(' '),
    }
  }, [rows, first, count, column, logAxis])
  const axis = unit === 'K' ? 'Temperature' : 'Wavelength'
  const title = property ? property.label + ' (' + property.unit + ')' : label(columns[column - 1])
  const headings = [axis + ' (' + unit + ')', ...(property ? [title] : columns.map(label))]
  const exportData = () =>
    download(
      new Blob([[headings.join(','), ...rows.map((r) => r.join(','))].join('\n')], { type: 'text/csv' }),
      property
        ? 'temperature-fit-samples.csv'
        : modeled
          ? 'dispersion-fit-samples.csv'
          : 'spectral-source-data.csv',
    )
  return (
    <section className="mlSpectrum" aria-label={property ? 'Temperature fit samples' : 'Optical samples'}>
      <div className="mlSpectrumTools">
        {columns.length > 1 ? (
          <select
            aria-label="Optical property"
            value={column}
            onChange={(e) => choose(Number(e.target.value))}
          >
            {columns.map((key, i) => (
              <option key={key} value={i + 1}>
                {label(key)}
              </option>
            ))}
          </select>
        ) : (
          <strong>{title}</strong>
        )}
        <button type="button" aria-pressed={!table} onClick={() => showTable(false)}>
          Graph
        </button>
        <button type="button" aria-pressed={table} onClick={() => showTable(true)}>
          Table
        </button>
        <button type="button" onClick={exportData}>
          Export CSV
        </button>
      </div>
      {table ? (
        <div className="mlSpectrumTable" tabIndex={0}>
          <table>
            <thead>
              <tr>
                {headings.map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {plot.visible.slice(tablePage * 100, (tablePage + 1) * 100).map((r, i) => (
                <tr key={i}>
                  {r.map((v, j) => (
                    <td key={j}>{v}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <svg
          viewBox="0 0 400 184"
          role="img"
          aria-label={title + ' by ' + axis.toLowerCase() + ' (' + unit + ')'}
          onPointerMove={(e) => {
            const rect = e.currentTarget.getBoundingClientRect()
            const x = ((e.clientX - rect.left) * 400) / rect.width
            if (x < 78 || x > 378) return
            const target = plot.left + ((x - 78) * (plot.right - plot.left)) / 300
            let nearest = 0
            for (let i = 1; i < count; i++)
              if (Math.abs(plot.visible[i][0] - target) < Math.abs(plot.visible[nearest][0] - target))
                nearest = i
            select(first + nearest)
          }}
        >
          {[0, 1, 2, 3, 4].map((i) => {
            const y = 146 - 32 * i
            const value = plot.low + (i * (plot.high - plot.low)) / 4
            return (
              <g key={i}>
                <path d={'M78 ' + y + 'H378'} stroke="var(--line)" />
                {(plot.low !== plot.high || i === 2) && (
                  <text x="72" y={y + 4} textAnchor="end">
                    {tick(logAxis ? 10 ** value : value)}
                  </text>
                )}
                {(plot.left !== plot.right || i === 2) && (
                  <text x={78 + 75 * i} y="163" textAnchor="middle">
                    {tick(plot.left + (i * (plot.right - plot.left)) / 4)}
                  </text>
                )}
              </g>
            )
          })}
          <text x="228" y="180" textAnchor="middle">
            {axis} ({unit})
          </text>
          <polyline points={plot.points} stroke="var(--teal)" strokeWidth="1.8" fill="none" />
          <path d={'M' + plot.px(row[0]) + ' 18V146'} stroke="var(--muted)" />
          <circle
            cx={plot.px(row[0])}
            cy={plot.py(logAxis ? Math.log10(row[column]) : row[column])}
            r="3.5"
            fill="var(--teal)"
          />
        </svg>
      )}
      {table && count > 100 && (
        <div className="mlSpectrumTools">
          <button type="button" disabled={tablePage === 0} onClick={() => setPage(tablePage - 1)}>
            Previous rows
          </button>
          <small>
            Rows {tablePage * 100 + 1}–{Math.min(count, (tablePage + 1) * 100)} of {count}
          </small>
          <button
            type="button"
            disabled={(tablePage + 1) * 100 >= count}
            onClick={() => setPage(tablePage + 1)}
          >
            Next rows
          </button>
        </div>
      )}
      <output>
        {tick(row[0])} {unit} ·{' '}
        {property
          ? tick(row[1]) + ' ' + property.unit
          : columns.map((c, i) => c + ' = ' + tick(row[i + 1])).join(' · ')}
      </output>
      <input
        type="range"
        aria-label={modeled ? 'Fit sample' : 'Source sample'}
        aria-valuetext={row[0] + ' ' + unit}
        min={first}
        max={first + count - 1}
        value={index}
        onChange={(e) => select(Number(e.target.value))}
      />
      <div className="mlSpectrumTools">
        <button
          type="button"
          disabled={count <= 2}
          onClick={() => {
            pan(index)
            setZoom(zoom * 2)
          }}
        >
          Zoom in
        </button>
        <button
          type="button"
          disabled={zoom === 1}
          onClick={() => {
            pan(0)
            setZoom(1)
          }}
        >
          Reset view
        </button>
        <label>
          <input
            type="checkbox"
            checked={logAxis}
            disabled={!logSupported}
            onChange={(e) => setLog(e.target.checked)}
          />{' '}
          Log scale
        </label>
      </div>
      {zoom > 1 && (
        <label>
          Pan {axis.toLowerCase()} range
          <input
            type="range"
            min="0"
            max={rows.length - count}
            value={first}
            onChange={(e) => pan(Number(e.target.value))}
          />
        </label>
      )}
      <small>
        {property
          ? 'Sampled published fit'
          : modeled
            ? 'Sampled dispersion fit'
            : 'Source samples connected in order'}{' '}
        · {rows.length} points
      </small>
    </section>
  )
}
