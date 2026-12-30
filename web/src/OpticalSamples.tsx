import { useDisplay } from './Display'
import { useLayoutEffect, useMemo, useRef, useState } from 'react'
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
  comparison,
  seriesName,
  ariaLabel,
  fileName,
  sampleLabel,
  timeAxis,
}: {
  samples: Samples
  unit: '1' | 'nm' | 'µm' | 'K' | 's'
  modeled?: boolean
  property?: { label: string; unit: string }
  comparison?: { name: string; rows: number[][] }
  seriesName?: string
  ariaLabel?: string
  fileName?: string
  sampleLabel?: string
  timeAxis?: string
}) {
  const display = useDisplay()
  const container = useRef<HTMLElement>(null)
  const [width, resize] = useState(400)
  useLayoutEffect(() => {
    const observer = new ResizeObserver(([entry]) => {
      if (entry.contentRect.width) resize(Math.max(280, Math.floor(entry.contentRect.width)))
    })
    observer.observe(container.current!)
    return () => observer.disconnect()
  }, [])
  const span = width - 112
  const centre = 92 + span / 2
  const [column, choose] = useState(1)
  const [cursor, select] = useState(0)
  const [zoom, setZoom] = useState(1)
  const [start, pan] = useState(0)
  const [table, showTable] = useState(false)
  const [compareTable, showCompareTable] = useState(false)
  const [page, setPage] = useState(0)
  const [log, setLog] = useState(false)
  const { columns, rows } = samples
  const count = Math.min(rows.length, Math.max(2, Math.ceil(rows.length / zoom)))
  const first = Math.min(start, rows.length - count)
  const index = Math.max(first, Math.min(first + count - 1, cursor))
  const row = rows[index]
  const logSupported = useMemo(
    () => rows.every((r) => r[column] > 0) && (!comparison || comparison.rows.every((r) => r[column] > 0)),
    [rows, column, comparison],
  )
  const logAxis = log && logSupported
  const plot = useMemo(() => {
    const visible = rows.slice(first, first + count)
    const x = visible.map((r) => r[0])
    const y = visible.map((r) => (logAxis ? Math.log10(r[column]) : r[column]))
    const compare = comparison?.rows.filter((r) => zoom === 1 || (x[0] <= r[0] && r[0] <= x.at(-1)!)) || []
    const compareX = compare.map((r) => r[0])
    const left = Math.min(...x, ...compareX),
      right = Math.max(...x, ...compareX)
    const compareY = compare.map((r) => (logAxis ? Math.log10(r[column]) : r[column]))
    const low = Math.min(...y, ...compareY),
      high = Math.max(...y, ...compareY)
    const px = (v: number) => (left === right ? centre : 92 + (span * (v - left)) / (right - left))
    const py = (v: number) => (high === low ? 82 : 146 - (128 * (v - low)) / (high - low))
    return {
      visible,
      compare,
      comparePoints: compare
        .map((r, i) => px(r[0]).toFixed(3) + ',' + py(compareY[i]).toFixed(3))
        .join(' '),
      left,
      right,
      low,
      high,
      px,
      py,
      points: visible.map((r, i) => px(r[0]).toFixed(3) + ',' + py(y[i]).toFixed(3)).join(' '),
    }
  }, [rows, first, count, column, logAxis, comparison, zoom, centre, span])
  const axis = unit === '1' ? 'cos θ' : unit === 'K' ? 'Temperature' : unit === 's' ? timeAxis || 'Elapsed time' : 'Wavelength'
  const title = property ? property.label + ' (' + property.unit + ')' : label(columns[column - 1])
  const headings = [axis + ' (' + unit + ')', ...(property ? [title] : columns.map(label))]
  // A shared wavelength may have a different row number in each source.
  // Ambiguous duplicate abscissas stay visible on the plot without a spurious cursor value.
  const matched = useMemo(() => {
    const same = comparison?.rows.filter(sample => sample[0] === row[0])
    return same?.length === 1 ? same[0][column] : undefined
  }, [comparison, row, column])
  const tableRows = compareTable && comparison ? plot.compare : plot.visible
  const tablePage = Math.max(0, Math.min(page, Math.ceil(tableRows.length / 100) - 1))
  const exportData = () => {
    const quote = (value: string) => '"' + value.replaceAll('"', '""') + '"'
    const data = comparison
      ? [
          'Dataset,' + headings.join(','),
          ...rows.map((r) => quote(seriesName || 'Selected material') + ',' + r.join(',')),
          ...comparison.rows.map((r) => quote(comparison.name) + ',' + r.join(',')),
        ]
      : [headings.join(','), ...rows.map((r) => r.join(','))]
    download(
      new Blob([data.join('\n')], { type: 'text/csv' }),
      fileName || (property
        ? 'temperature-fit-samples.csv'
        : modeled
          ? 'dispersion-fit-samples.csv'
          : 'spectral-source-data.csv'),
    )
  }
  return (
    <section ref={container} className="mlSpectrum" aria-label={ariaLabel ?? (property ? 'Temperature fit samples' : 'Optical samples')}>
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
      {comparison &&
        (table ? (
          <label>
            Table dataset
            <select
              value={compareTable ? 'comparison' : 'selected'}
              onChange={(e) => {
                showCompareTable(e.target.value === 'comparison')
                setPage(0)
              }}
            >
              <option value="selected">{seriesName}</option>
              <option value="comparison">{comparison.name}</option>
            </select>
          </label>
        ) : (
          <div className="mlSpectrumLegend">
            <span>{seriesName}</span>
            <span>{comparison.name}</span>
          </div>
        ))}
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
              {tableRows.slice(tablePage * 100, (tablePage + 1) * 100).map((r, i) => (
                <tr key={i}>
                  {r.map((v, j) => (
                    <td key={j} title={String(v)}>{display.number(v)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <svg
          viewBox={`0 0 ${width} 184`}
          role="img"
          aria-label={title + ' by ' + axis.toLowerCase() + ' (' + unit + ')'}
          onPointerMove={(e) => {
            const rect = e.currentTarget.getBoundingClientRect()
            const x = ((e.clientX - rect.left) * width) / rect.width
            if (x < 92 || x > 92 + span) return
            const target = plot.left + ((x - 92) * (plot.right - plot.left)) / span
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
                <path d={`M92 ${y}H${92 + span}`} stroke="var(--line)" />
                {(plot.low !== plot.high || i === 2) && (
                  <text x="86" y={y + 4} textAnchor="end">
                    {tick(logAxis ? 10 ** value : value)}
                  </text>
                )}
                {(plot.left === plot.right ? i === 2 : i === 0 || i === 4 || span >= (i === 2 ? 350 : 580)) && (
                  <text x={92 + span * i / 4} y="163" textAnchor={i === 0 ? 'start' : i === 4 ? 'end' : 'middle'}>
                    {tick(plot.left + (i * (plot.right - plot.left)) / 4)}
                  </text>
                )}
              </g>
            )
          })}
          <text x={centre} y="180" textAnchor="middle">
            {axis} ({unit})
          </text>
          <polyline points={plot.points} stroke="var(--teal)" strokeWidth="1.8" fill="none" />
          {plot.comparePoints && (
            <polyline
              points={plot.comparePoints}
              stroke="#a55719"
              strokeWidth="1.8"
              strokeDasharray="4 2"
              fill="none"
            />
          )}
          <path d={'M' + plot.px(row[0]) + ' 18V146'} stroke="var(--muted)" />
          {matched !== undefined && <circle cx={plot.px(row[0])}
            cy={plot.py(logAxis ? Math.log10(matched) : matched)} r="3.5" fill="#a55719" />}
          <circle
            cx={plot.px(row[0])}
            cy={plot.py(logAxis ? Math.log10(row[column]) : row[column])}
            r="3.5"
            fill="var(--teal)"
          />
        </svg>
      )}
      {table && tableRows.length > 100 && (
        <div className="mlSpectrumTools">
          <button type="button" disabled={tablePage === 0} onClick={() => setPage(tablePage - 1)}>
            Previous rows
          </button>
          <small>
            Rows {tablePage * 100 + 1}–{Math.min(tableRows.length, (tablePage + 1) * 100)} of{' '}
            {tableRows.length}
          </small>
          <button
            type="button"
            disabled={(tablePage + 1) * 100 >= tableRows.length}
            onClick={() => setPage(tablePage + 1)}
          >
            Next rows
          </button>
        </div>
      )}
      <output>
        {unit === '1' && 'cos θ = '}{tick(row[0])} {unit !== '1' && unit} ·{' '}
        {matched !== undefined && seriesName && seriesName + ' · '}
        {property
          ? tick(row[1]) + ' ' + property.unit
          : columns.map((c, i) => c + ' = ' + tick(row[i + 1])).join(' · ')}
        {matched !== undefined && comparison && <> · {comparison.name} · {tick(matched)} {property?.unit}</>}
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
        {sampleLabel ?? (property
          ? 'Sampled published fit'
          : modeled
            ? 'Sampled dispersion fit'
            : 'Source samples connected in order')}{' '}
        · {rows.length} points
      </small>
    </section>
  )
}
