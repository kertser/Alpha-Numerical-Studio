import { useEffect, useRef } from 'react'
import type { CartesianGridAnalysis } from '../../experiments/p2/contracts'
import type { CartesianGridReport } from './analysisReport'
import { colorLimits, rgba, transfer } from './colors'
import { lengthValue, useCoordinateUnit } from './CoordinateFields'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { displayUnit } from './fieldCatalogue'
import { describe, reading } from './ScientificChart'

const axes = ['X', 'Y', 'Z'] as const
const palette = rgba(transfer('Viridis', undefined, 0, 1).stops)

export function CartesianGridForm({ spec, change }: {
  spec: CartesianGridAnalysis; change: (next: CartesianGridAnalysis) => void
}) {
  const fixed = spec.counts.indexOf(1)
  const ranges = useRef(spec.minimum_m.map((low, i) => [low, spec.maximum_m[i]]))
  const { control, unit } = useCoordinateUnit([...spec.minimum_m, ...spec.maximum_m].every(Number.isFinite))
  function setSection(next: number) {
    const minimum_m: CartesianGridAnalysis['minimum_m'] = [...spec.minimum_m]
    const maximum_m: CartesianGridAnalysis['maximum_m'] = [...spec.maximum_m]
    const counts: CartesianGridAnalysis['counts'] = [...spec.counts]
    for (const [i, low] of spec.minimum_m.entries()) {
      const high = spec.maximum_m[i]
      if (i === next) {
        ranges.current[i] = [low, high]
        minimum_m[i] = maximum_m[i] = low + (high - low) / 2
        counts[i] = 1
      } else if (i === fixed) {
        const [previousLow, previousHigh] = ranges.current[i]
        minimum_m[i] = previousLow
        maximum_m[i] = previousHigh
        counts[i] = next === -1 ? 13 : 25
      }
    }
    change({ ...spec, counts, minimum_m, maximum_m })
  }
  function setBound(index: number, end: 'minimum_m' | 'maximum_m', value: number) {
    const position = lengthValue(value, unit, true)
    const next: CartesianGridAnalysis = { ...spec, minimum_m: [...spec.minimum_m], maximum_m: [...spec.maximum_m] }
    next[end][index] = position
    if (index === fixed) next.maximum_m[index] = position
    change(next)
  }
  const total = spec.counts.reduce((product, count) => product * count, 1)
  return <>
    {spec.dimension === 3 && <EngineeringField label="Grid type">
      <select value={fixed} onChange={e => setSection(Number(e.target.value))}>
        <option value={-1}>Volume</option>
        <option value={0}>YZ plane</option>
        <option value={1}>XZ plane</option>
        <option value={2}>XY plane</option>
      </select>
    </EngineeringField>}
    {control}
    {axes.slice(0, spec.dimension).map((axis, i) => (
      <fieldset className="cartesian-grid-axis" key={axis}>
        <legend>{axis} ({unit})</legend>
        <label>{i === fixed ? 'Position' : 'Minimum'}
          <input type="number" step="any" required
            aria-label={axis + (i === fixed ? ' position' : ' minimum')}
            value={Number.isFinite(spec.minimum_m[i]) ? lengthValue(spec.minimum_m[i], unit) : ''}
            onChange={e => setBound(i, 'minimum_m', e.target.valueAsNumber)} />
        </label>
        {i !== fixed && <>
          <label>Maximum
            <input type="number" step="any" required aria-label={axis + ' maximum'}
              value={Number.isFinite(spec.maximum_m[i]) ? lengthValue(spec.maximum_m[i], unit) : ''}
              onChange={e => setBound(i, 'maximum_m', e.target.valueAsNumber)} />
          </label>
          <label>Samples
            <input type="number" min={2} max={65} step={1} required aria-label={axis + ' samples'}
              value={spec.counts[i] || ''}
              onChange={e => {
                const counts: CartesianGridAnalysis['counts'] = [...spec.counts]
                counts[i] = e.target.valueAsNumber
                change({ ...spec, counts })
              }} />
          </label>
        </>}
      </fieldset>
    ))}
    <small>{Number.isFinite(total) && total.toLocaleString() + ' grid points · '}Maximum 16,384.</small>
  </>
}

export type GridView = { hash: string; normal: number; slice: number; point: [number, number] }

export function CartesianGridView({ report, view, update }: {
  report: CartesianGridReport; view?: GridView; update?: (view: GridView) => void
}) {
  const singleton = report.axes_m.findIndex(axis => axis.length === 1)
  const saved = view?.hash === report.sample_hash && Number.isInteger(view.normal) &&
    view.normal >= 0 && view.normal < 3 ? view : undefined
  const normal = singleton < 0 ? saved?.normal ?? 2 : singleton
  const { control, unit } = useCoordinateUnit(true)
  const canvas = useRef<HTMLCanvasElement>(null)
  const [widthAxis, heightAxis] = [0, 1, 2].filter(axis => axis !== normal)
  const x = report.axes_m[widthAxis], y = report.axes_m[heightAxis], z = report.axes_m[normal]
  const n = x.length, m = y.length
  const slice = saved && Number.isInteger(saved.slice) && saved.slice >= 0 && saved.slice < z.length
    ? saved.slice : Math.floor(z.length / 2)
  const point: [number, number] = Array.isArray(saved?.point) && saved.point.length === 2 &&
    saved.point.every((value, i) => Number.isInteger(value) && value >= 0 && value < (i ? m : n)) ? saved.point : [0, 0]
  const width = 600, height = Math.max(130, Math.min(360, Math.round(width * (y[m - 1] - y[0]) / (x[n - 1] - x[0]))))
  const low = report.minimum ?? 0, high = report.maximum ?? 1
  const { minimum, maximum } = colorLimits(low, high)
  function indices(i: number, j: number) {
    const index = [0, 0, 0]
    index[normal] = slice
    index[widthAxis] = i
    index[heightAxis] = j
    return index
  }
  function sample(index: number[]) {
    const [i, j, k] = index
    return report.values[(i * report.axes_m[1].length + j) * report.axes_m[2].length + k]
  }
  useEffect(() => {
    const drawing = canvas.current?.getContext('2d')
    if (!drawing) return
    for (let i = 0; i < n; i++) {
      for (let j = 0; j < m; j++) {
        const value = sample(indices(i, j))
        const level = value === null ? 0 : Math.round(1023 * (value - minimum) / (maximum - minimum))
        const offset = 4 * Math.max(0, Math.min(1023, level))
        drawing.fillStyle = value === null ? '#e3eaf1' : `rgb(${palette[offset]}, ${palette[offset + 1]}, ${palette[offset + 2]})`
        const left = Math.round(i * width / n), top = Math.round((m - 1 - j) * height / m)
        const right = Math.round((i + 1) * width / n), bottom = Math.round((m - j) * height / m)
        drawing.fillRect(left, top, right - left, bottom - top)
      }
    }
    drawing.strokeStyle = 'white'
    drawing.lineWidth = 2
    drawing.strokeRect(point[0] * width / n + 1, (m - 1 - point[1]) * height / m + 1, width / n - 2, height / m - 2)
  }, [report, normal, slice, point[0], point[1]])
  function select(i: number, j: number) {
    update?.({ hash: report.sample_hash, normal, slice,
      point: [Math.max(0, Math.min(n - 1, i)), Math.max(0, Math.min(m - 1, j))] })
  }
  const index = indices(...point)
  const value = sample(index)
  const fieldUnit = displayUnit(report.source.quantity.unit)
  const coordinate = (position: number) => reading(lengthValue(position, unit), unit)
  return <section className="cartesian-grid-view" aria-label="Sampled grid">
    <div className="grid-view-controls">
      {control}
      {singleton < 0 && <>
        <EngineeringField label="Slice normal">
          <select value={normal} onChange={e => {
            const axis = Number(e.target.value)
            update?.({ hash: report.sample_hash, normal: axis, slice: Math.floor(report.axes_m[axis].length / 2), point: [0, 0] })
          }}>
            {axes.map((axis, i) => <option key={axis} value={i}>{axis}</option>)}
          </select>
        </EngineeringField>
        <EngineeringField label="Slice">
          <input type="range" min="0" max={z.length - 1} value={slice}
            aria-valuetext={coordinate(z[slice])}
            onChange={e => update?.({ hash: report.sample_hash, normal, slice: e.target.valueAsNumber, point })} />
        </EngineeringField>
      </>}
    </div>
    <figure>
      <figcaption>{axes[widthAxis]}{axes[heightAxis]} · {axes[normal]} = {coordinate(z[slice])}
        {report.inside > 0 && (' · ' + reading(minimum, fieldUnit) + ' to ' + reading(maximum, fieldUnit))}</figcaption>
      <canvas ref={canvas} width={width} height={height} tabIndex={0} aria-label="Grid sample map"
        onPointerDown={e => {
          const box = e.currentTarget.getBoundingClientRect()
          select(Math.floor(n * (e.clientX - box.left) / box.width), m - 1 - Math.floor(m * (e.clientY - box.top) / box.height))
        }}
        onKeyDown={e => {
          const offsets: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }
          const delta = offsets[e.key]
          if (delta) {
            e.preventDefault()
            select(point[0] + delta[0], point[1] + delta[1])
          }
        }} />
    </figure>
    <div className="grid-axis-range">
      <span>{axes[widthAxis]} · {coordinate(x[0])} to {coordinate(x[n - 1])}</span>
      <span>{axes[heightAxis]} · {coordinate(y[0])} to {coordinate(y[m - 1])}</span>
    </div>
    {report.inside > 0 && <div className="grid-colour-legend" aria-label={fieldUnit + ' scale'}>
      <span>{describe(minimum)}</span>
      <span style={{ background: `linear-gradient(to right, ${transfer('Viridis', undefined, 0, 1).stops.map(s => s.color).join(',')})` }} />
      <span>{reading(maximum, fieldUnit)}</span>
    </div>}
    <output aria-live="polite">
      {index.map((i, axis) => axes[axis] + ' = ' + coordinate(report.axes_m[axis][i])).join(' · ')}
      {' · '}{value === null ? 'Outside field' : reading(value, fieldUnit)}
    </output>
    <PropertyFacts rows={[
      ['Coverage', `${report.inside.toLocaleString()} of ${report.values.length.toLocaleString()} sampled points`],
      ['Method', report.method],
    ]} />
  </section>
}
