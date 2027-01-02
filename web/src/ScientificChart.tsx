import { useEffect, useRef, useState } from 'react'
import { chartScale } from './fieldCatalogue'
import './spatial-probe.css'

export type ProfileSample = { parameter?: number; angle_deg?: number; distance_m: number; xyz_m: number[]; value: number | null }
export const describe = (n: number) => Number(n.toPrecision(7)).toString()
export const reading = (value: number, unit: string) =>
  unit && unit !== '1' ? describe(value) + ' ' + unit : describe(value)
const inset = { x: 76, y: 16, right: 12, bottom: 28 }
const identity = (value: number) => value

export function BinnedChart({ edges, heights, ordinate, quantity, caption, edgeUnit = '', formatEdge, formatHeight }: {
  edges: number[]
  heights: number[]
  ordinate: string
  quantity: string
  caption: string
  edgeUnit?: string
  formatEdge: (value: number) => string
  formatHeight: (value: number) => string
}) {
  const maximum = Math.max(...heights)
  const width = 204 / heights.length
  return <>
    <figure className="profile-chart">
      <figcaption>{caption}</figcaption>
      <svg viewBox="0 0 270 124" role="img" aria-label={`${quantity} histogram. ${ordinate}.`}>
        <path d="M54 17 V98 H258" fill="none" stroke="var(--stroke)" />
        <text textAnchor="end" x="50" y="21" fill="var(--muted)" fontSize="11">{formatHeight(maximum)}</text>
        <text textAnchor="end" x="50" y="102" fill="var(--muted)" fontSize="11">0</text>
        {heights.map((value, index) => {
          const height = maximum > 0 ? 78 * value / maximum : 0
          return <rect key={index} x={54 + index * width + 1} y={98 - height}
            width={width - 2} height={height} fill="var(--chart-ink)">
            <title>{formatEdge(edges[index])}–{formatEdge(edges[index + 1])} · {formatHeight(value)}</title>
          </rect>
        })}
        {edges[0] === edges.at(-1) ? (
          <text textAnchor="middle" x="156" y="115" fill="var(--muted)" fontSize="11">{formatEdge(edges[0])}</text>
        ) : (
          <>
            <text x="54" y="115" fill="var(--muted)" fontSize="11">{formatEdge(edges[0])}</text>
            <text textAnchor="end" x="258" y="115" fill="var(--muted)" fontSize="11">{formatEdge(edges.at(-1)!)}</text>
          </>
        )}
      </svg>
    </figure>
    <details>
      <summary>Bin values</summary>
      <div className="analysis-table">
        <table>
          <thead><tr><th scope="col">Minimum</th><th scope="col">Maximum</th><th scope="col">{ordinate}</th></tr></thead>
          <tbody>{heights.map((value, index) => <tr key={index}>
            <td>{edges[index]}{edgeUnit}</td><td>{edges[index + 1]}{edgeUnit}</td><td>{formatHeight(value)}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </details>
  </>
}

function tickLabels(ticks: number[]) {
  let precision = 4
  let labels = ticks.map((value) => value.toPrecision(precision))
  while (new Set(labels).size < ticks.length && precision < 17) {
    precision++
    labels = ticks.map((value) => value.toPrecision(precision))
  }
  return labels
}

export function ProfileChart({
  series,
  ordinate,
  active,
  select,
  unit,
  logarithmic = false,
  vertices,
}: {
  ordinate?: string
  series: { label: string; samples: ProfileSample[] }[]
  active: number
  select: (i: number) => void
  unit: string
  logarithmic?: boolean
  vertices?: number[]
}) {
  const [lengthUnit, multiplier] = chartScale('m', series[0].samples.at(-1)?.distance_m ?? 0)
  return (
    <XYChart
      series={series.map(({ label, samples }) => ({
        label, samples: samples.map(({ distance_m, value }) => ({ coordinate: distance_m * multiplier, value })),
      }))}
      active={active} select={select} unit={unit} logarithmic={logarithmic}
      ordinate={ordinate} argument="Distance" argumentUnit={lengthUnit} label={vertices ? "Polyline profile" : "Line profile"} vertices={vertices}
    />
  )
}

export function XYChart({ series, ordinate, active, select, unit, logarithmic, logArgument = false,
  argument, argumentUnit, label, vertices, markSamples = false, separateMarkers = false, stems = false,
  integerTicks = false, table = true, ordinateResolution = 0 }: {
  ordinate?: string
  series: { label: string; samples: { coordinate: number; value: number | null }[] }[]
  active: number
  select: (i: number) => void
  unit: string
  logarithmic: boolean
  logArgument?: boolean
  argument: string
  argumentUnit: string
  label: string
  vertices?: number[]
  markSamples?: boolean
  separateMarkers?: boolean
  stems?: boolean
  integerTicks?: boolean
  table?: boolean
  ordinateResolution?: number
}) {
  const samples = series[0].samples
  const canvas = useRef<HTMLCanvasElement>(null)
  const [zoom, setZoom] = useState<{ from: number; to: number }>()
  const limited = zoom && zoom.to < samples.length && active >= zoom.from && active <= zoom.to
  const from = limited ? zoom.from : 0
  const to = limited ? zoom.to : samples.length - 1
  const start = samples[from].coordinate
  const end = samples[to].coordinate
  const span = to - from
  const scaleX = logArgument ? Math.log10 : identity
  const xMin = scaleX(start)
  const xMax = scaleX(end)

  type Hit = { index: number; x: number; width: number }
  const [hover, inspect] = useState<Hit>()
  const [anchor, begin] = useState<Hit>()
  const hit = hover && hover.index >= from && hover.index <= to ? hover : undefined
  const band = hit && anchor && Math.abs(anchor.x - hit.x) > 5 && Math.abs(anchor.index - hit.index) >= 2
  function nearestSample(event: React.PointerEvent<HTMLCanvasElement>): Hit {
    const { left, width } = event.currentTarget.getBoundingClientRect()
    const span = Math.max(1, width - inset.x - inset.right)
    const at = xMin + (xMax - xMin) * (event.clientX - left - inset.x) / span
    let index = from
    for (let i = from + 1; i <= to; i++) {
      if (Math.abs(scaleX(samples[i].coordinate) - at) < Math.abs(scaleX(samples[index].coordinate) - at))
        index = i
    }
    const fraction = xMax === xMin ? .5 : (scaleX(samples[index].coordinate) - xMin) / (xMax - xMin)
    return { index, width, x: inset.x + span * fraction }
  }

  function finishDrag(event: React.PointerEvent<HTMLCanvasElement>) {
    if (!anchor || !event.currentTarget.hasPointerCapture(event.pointerId)) return
    const end = nearestSample(event)
    const from = Math.min(anchor.index, end.index)
    const to = Math.max(anchor.index, end.index)
    begin(undefined)
    inspect(undefined)
    if (to - from >= 2 && Math.abs(anchor.x - end.x) > 5) {
      setZoom({ from, to })
      if (active < from || active > to) select(Math.round((from + to) / 2))
    } else select(end.index)
  }

  function moveTo(index: number) {
    inspect(undefined)
    const next = Math.max(0, Math.min(samples.length - 1, index))
    if (limited && (next < from || next > to)) {
      const first = next < from ? next : next - span
      setZoom({ from: first, to: first + span })
    }
    select(next)
  }

  function zoomIn() {
    const nextSpan = Math.ceil(span / 2)
    const first = Math.min(to - nextSpan, Math.max(from, active - Math.floor(nextSpan / 2)))
    setZoom({ from: first, to: first + nextSpan })
  }

  useEffect(() => {
    if (zoom && !limited) setZoom(undefined)
  }, [zoom, limited])

  useEffect(() => {
    const element = canvas.current
    const ctx = element?.getContext('2d')
    if (!element || !ctx) return
    const visible = series.map(({ samples }) => samples.slice(from, to + 1))
    const values = visible.flatMap((samples) => samples.flatMap(({ value }) => value === null ? [] : [value]))
    const project = logarithmic ? Math.log10 : identity
    const fromZero = stems && !logarithmic
    const lo = Math.min(fromZero ? 0 : Infinity, ...values)
    const hi = Math.max(fromZero ? 0 : -Infinity, ...values)
    const precision = Math.max(ordinateResolution, 256 * Number.EPSILON * Math.max(Math.abs(lo), Math.abs(hi)))
    const flat = values.length > 0 && hi - lo <= precision
    const render = () => {
      const { width, height } = element.getBoundingClientRect()
      if (width <= inset.x + inset.right) return
      const scale = window.devicePixelRatio || 1
      element.width = Math.round(width * scale)
      element.height = Math.round(height * scale)
      ctx.setTransform(scale, 0, 0, scale, 0, 0)
      const tokens = getComputedStyle(element)
      const color = (name: string) => tokens.getPropertyValue(name).trim()
      const left = inset.x
      const right = width - inset.right
      const bottom = height - inset.bottom
      const top = inset.y
      const x = (d: number) => xMax === xMin ? (left + right) / 2 : left + ((right - left) * (scaleX(d) - xMin)) / (xMax - xMin)
      const y = (v: number) =>
        flat ? (top + bottom) / 2 : bottom - ((bottom - top) * (project(v) - project(lo))) / (project(hi) - project(lo))
      ctx.strokeStyle = color('--stroke')
      ctx.beginPath()
      ctx.moveTo(left, top)
      ctx.lineTo(left, bottom)
      ctx.lineTo(right, bottom)
      ctx.stroke()
      ctx.fillStyle = color('--muted')
      ctx.font = '12px system-ui'
      const leftLabel = describe(start)
      const rightLabel = describe(end) + ' ' + argumentUnit
      const maxLabel = (right - left - 8) / 2
      ctx.fillText(leftLabel, left, bottom + 16, maxLabel)
      ctx.textAlign = 'right'
      ctx.fillText(rightLabel, right, bottom + 16, maxLabel)
      let occupied = left + Math.min(maxLabel, ctx.measureText(leftLabel).width) + 8
      const endLimit = right - Math.min(maxLabel, ctx.measureText(rightLabel).width) - 8
      const xLabel = (value: number) => {
        const text = describe(value)
        const half = ctx.measureText(text).width / 2
        const position = x(value)
        if (position - half < occupied || position + half > endLimit) return
        ctx.fillText(text, position, bottom + 16)
        occupied = position + half + 8
      }
      if (!values.length) return
      if (flat) {
        const midpoint = lo + (hi-lo)/2
        ctx.fillText(describe(Math.abs(midpoint) < ordinateResolution ? 0 : midpoint), left - 4, y(lo) + 4, left - 8)
      } else {
        const ticks = Array.from({ length: 5 }, (_, tick) => {
          const at = (1 - tick / 4) * project(lo) + (tick / 4) * project(hi)
          // Round only the tick label when the endpoint differs from
          // zero by machine roundoff. Sample values retain their sign.
          return logarithmic ? 10 ** at : Math.abs(at) <= Number.EPSILON*(hi - lo) ? 0 : at
        })
        tickLabels(ticks).forEach((tickLabel, tick) => {
          const pos = bottom - (bottom - top) * tick / 4
          ctx.fillText(tickLabel, left - 4, pos + 4, left - 8)
          if (tick > 0) {
            ctx.strokeStyle = color('--line')
            ctx.beginPath()
            ctx.moveTo(left, pos)
            ctx.lineTo(right, pos)
            ctx.stroke()
          }
        })
      }
      if (right - left > 320) {
        ctx.textAlign = 'center'
        if (logArgument) {
          const step = Math.max(1, Math.ceil((xMax - xMin) / 4))
          for (let power = Math.ceil(xMin); power < xMax; power += step) {
            if (power > xMin) {
              const value = 10 ** power
              xLabel(value)
            }
          }
        } else {
          for (let tick = 1; tick < 4; tick++) {
            const value = xMin + (xMax - xMin) * tick / 4
            xLabel(integerTicks ? Math.round(value) : value)
          }
        }
      }
      if (vertices) {
        ctx.save()
        ctx.strokeStyle = color('--muted')
        ctx.setLineDash([3, 4])
        ctx.lineWidth = 1
        ctx.beginPath()
        for (const index of vertices) {
          if (index <= from || index >= to) continue
          const px = x(samples[index].coordinate)
          ctx.moveTo(px, top)
          ctx.lineTo(px, bottom)
        }
        ctx.stroke()
        ctx.restore()
      }
      const inks = [color('--chart-ink'), color('--color-info'), color('--tool-ink'), color('--chart-violet')]
      if (!logarithmic && lo < 0 && hi > 0) {
        ctx.strokeStyle = color('--muted')
        ctx.beginPath()
        ctx.moveTo(left, y(0))
        ctx.lineTo(right, y(0))
        ctx.stroke()
      }
      visible.forEach((curve, curveIndex) => {
        ctx.strokeStyle = inks[curveIndex % inks.length]
        ctx.setLineDash([[], [5, 4], [2, 3], [9, 3, 2, 3]][curveIndex % inks.length])
        ctx.lineWidth = 2
        ctx.beginPath()
        let connected = false
        for (const sample of curve) {
          if (sample.value === null) {
            connected = false
            continue
          }
          const px = x(sample.coordinate)
          const py = y(sample.value)
          if (fromZero) {
            ctx.moveTo(px, y(0))
            ctx.lineTo(px, py)
          } else if (connected && !separateMarkers) ctx.lineTo(px, py)
          else {
            ctx.moveTo(px - 1, py)
            ctx.lineTo(px, py)
          }
          connected = true
        }
        ctx.stroke()
        if (markSamples) {
          ctx.fillStyle = inks[curveIndex % inks.length]
          for (const sample of curve) {
            if (sample.value === null) continue
            ctx.beginPath()
            ctx.arc(x(sample.coordinate), y(sample.value), 2.5, 0, 2 * Math.PI)
            ctx.fill()
          }
        }
      })
      ctx.setLineDash([])
      const item = samples[active]
      const px = x(item.coordinate)
      ctx.strokeStyle = color('--muted')
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(px, top)
      ctx.lineTo(px, bottom)
      ctx.stroke()
      series.forEach((curve, curveIndex) => {
        const value = curve.samples[active]?.value
        if (value == null) return
        ctx.fillStyle = inks[curveIndex % inks.length]
        ctx.beginPath()
        ctx.arc(px, y(value), 4, 0, 2 * Math.PI)
        ctx.fill()
      })
    }
    render()
    const observer = new ResizeObserver(render)
    observer.observe(element)
    return () => observer.disconnect()
  }, [active, start, end, from, to, samples, series, logarithmic, logArgument, argumentUnit, xMin, xMax, scaleX, vertices, markSamples, separateMarkers, stems, integerTicks, ordinateResolution])
  return (
    <figure className="profile-chart">
      <figcaption>
        <span>{ordinate ?? (series.length === 1 ? series[0].label : 'Value')} ({unit}){logarithmic && ' · Log scale'} · {argument}{argumentUnit && ' (' + argumentUnit + ')'}{logArgument && ' · Log scale'}</span>
        {(span > 2 || limited) && <span className="profile-zoom">
          <button type="button" disabled={span <= 2} onClick={zoomIn}>Zoom in</button>
          {limited && <button type="button" onClick={() => setZoom(undefined)}>Reset zoom</button>}
        </span>}
      </figcaption>
      {series.length > 1 && (
        <ul className="profile-legend" aria-label="Curves">
          {series.map(({ label }) => <li key={label}>{label}</li>)}
        </ul>
      )}
      <div className="profile-plot">
        <canvas
          ref={canvas}
          role="img"
          tabIndex={0}
          aria-keyshortcuts="ArrowLeft ArrowRight Home End Escape"
          onKeyDown={(event) => {
            if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
            if (event.key === 'Escape' && (limited || anchor)) {
              event.preventDefault()
              event.stopPropagation()
              if (anchor) begin(undefined)
              else setZoom(undefined)
              inspect(undefined)
              return
            }
            const target = { ArrowLeft: active - 1, ArrowRight: active + 1, Home: 0, End: samples.length - 1 }
            if (!Object.hasOwn(target, event.key)) return
            event.preventDefault()
            event.stopPropagation()
            moveTo(target[event.key as keyof typeof target])
          }}
          aria-label={`${label} in ${unit} by ${argument.toLowerCase()} in ${argumentUnit}. Use left and right arrows to select samples. Drag over a range to zoom.${table ? ' The samples are available in the table.' : ''}`}
          onPointerDown={event => {
            if (event.button !== 0 || !event.isPrimary) return
            event.currentTarget.setPointerCapture(event.pointerId)
            const start = nearestSample(event)
            begin(start)
            inspect(start)
          }}
          onPointerMove={event => {
            if (!event.isPrimary) return
            const next = nearestSample(event)
            if (next.index !== hit?.index || next.width !== hit.width) inspect(next)
          }}
          onPointerUp={finishDrag}
          onLostPointerCapture={() => begin(undefined)}
          onPointerCancel={() => { begin(undefined); inspect(undefined) }}
          onPointerLeave={() => { if (!anchor) inspect(undefined) }}
        />
        {hit && (
          <>
            <div className="profile-guide" aria-hidden="true" style={{
              left: band ? Math.min(anchor.x, hit.x) : hit.x,
              width: band ? Math.abs(anchor.x - hit.x) : 0,
              top: inset.y, bottom: inset.bottom,
            }} />
            <div className="profile-reading" aria-hidden="true" style={hit.x > hit.width / 2 ?
              { right: hit.width - hit.x + 8 } : { left: hit.x + 8 }}>
              <b>{argument} · {band && describe(samples[anchor.index].coordinate) + ' → '}
                {reading(samples[hit.index].coordinate, argumentUnit)}</b>
              {series.map((curve, i) => {
                const value = curve.samples[hit.index]?.value
                return <span key={i}>{curve.label} · {value == null ? 'No sample' : reading(value, unit)}</span>
              })}
            </div>
          </>
        )}
      </div>
    </figure>
  )
}
