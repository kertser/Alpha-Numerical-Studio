import { useMemo, useState } from 'react'
import { opticalSamples } from './optical'

export function OpticalSamples({ title, text }: { title: string; text: string }) {
  const samples = useMemo(() => opticalSamples(title, text), [title, text])
  const [column, choose] = useState(1)
  const [index, select] = useState(0)
  const plot = useMemo(() => {
    if (!samples) return
    const { rows } = samples
    const x = rows.map((r) => r[0]),
      y = rows.map((r) => r[column])
    const left = Math.min(...x),
      right = Math.max(...x),
      low = Math.min(...y),
      high = Math.max(...y)
    if (right === left) return
    const px = (v: number) => 66 + (312 * (v - left)) / (right - left)
    const py = (v: number) => (high === low ? 82 : 146 - (128 * (v - low)) / (high - low))
    const points = rows.map((r) => px(r[0]).toFixed(3) + ',' + py(r[column]).toFixed(3)).join(' ')
    return { px, py, points, left, right, low, high }
  }, [samples, column])
  if (!plot || !samples)
    return (
      <details>
        <summary>{title}</summary>
        <pre>{text}</pre>
      </details>
    )
  const { columns, rows } = samples
  const row = rows[index]
  const label = (value: string) => (value === 'n' ? 'Refractive index n' : 'Extinction coefficient k')
  const tick = (v: number) => Number(v.toPrecision(4))
  return (
    <section className="mlSpectrum" aria-label="Optical samples">
      <label>
        Optical property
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
      </label>
      <svg
        viewBox="0 0 400 184"
        role="img"
        aria-label={label(columns[column - 1]) + ' by wavelength in micrometres'}
      >
        <path d="M66 18V146H378" fill="none" stroke="currentColor" />
        <text x="60" y={plot.high === plot.low ? 86 : 22} textAnchor="end">
          {tick(plot.high)}
        </text>
        {plot.high !== plot.low && (
          <text x="60" y="150" textAnchor="end">
            {tick(plot.low)}
          </text>
        )}
        <text x="66" y="165">
          {tick(plot.left)}
        </text>
        <text x="378" y="165" textAnchor="end">
          {tick(plot.right)}
        </text>
        <text x="222" y="178" textAnchor="middle">
          Wavelength (µm)
        </text>
        <polyline points={plot.points} stroke="#087db4" strokeWidth="1.8" fill="none" />
        <circle cx={plot.px(row[0])} cy={plot.py(row[column])} r="4" fill="currentColor" />
      </svg>
      <output>
        {row[0]} µm · {columns.map((c, i) => c + ' = ' + row[i + 1]).join(' · ')}
      </output>
      <input
        type="range"
        aria-label="Source sample"
        aria-valuetext={row[0] + ' µm'}
        min="0"
        max={rows.length - 1}
        value={index}
        onChange={(e) => select(Number(e.target.value))}
      />
      <details>
        <summary>
          {title} · {rows.length} samples
        </summary>
        <pre>{text}</pre>
      </details>
    </section>
  )
}
