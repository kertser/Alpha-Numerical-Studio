import { useEffect, useRef, useState } from 'react'
import './spatial-probe.css'

export type ProfileSample = { distance_m: number; xyz_m: number[]; value: number | null }
export const describe = (n: number) => Number(n.toPrecision(7)).toString()
const inset = { x: 58, y: 16, right: 12, bottom: 28 }

export function ProfileChart({
  series,
  active,
  select,
  unit,
  logarithmic = false,
}: {
  series: { label: string; samples: ProfileSample[] }[]
  active: number
  select: (i: number) => void
  unit: string
  logarithmic?: boolean
}) {
  const samples = series[0].samples
  const canvas = useRef<HTMLCanvasElement>(null)
  const [zoom, setZoom] = useState<{ from: number; to: number }>()
  const limited = zoom && zoom.to < samples.length && active >= zoom.from && active <= zoom.to
  const from = limited ? zoom.from : 0
  const to = limited ? zoom.to : samples.length - 1
  const start = samples[from].distance_m
  const end = samples[to].distance_m
  const span = to - from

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
    const project = logarithmic ? Math.log10 : (value: number) => value
    const lo = Math.min(...values)
    const hi = Math.max(...values)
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
      const x = (d: number) => left + ((right - left) * (d - start)) / (end - start)
      const y = (v: number) =>
        hi === lo ? (top + bottom) / 2 : bottom - ((bottom - top) * (project(v) - project(lo))) / (project(hi) - project(lo))
      ctx.strokeStyle = color('--stroke')
      ctx.beginPath()
      ctx.moveTo(left, top)
      ctx.lineTo(left, bottom)
      ctx.lineTo(right, bottom)
      ctx.stroke()
      ctx.fillStyle = color('--muted')
      ctx.font = '12px system-ui'
      ctx.fillText(describe(start), left, bottom + 16)
      ctx.textAlign = 'right'
      ctx.fillText(describe(end) + ' m', right, bottom + 16)
      if (!values.length) return
      if (hi === lo) {
        ctx.fillText(lo.toPrecision(4), left - 4, y(lo) + 4, left - 8)
      } else {
        for (let tick = 0; tick <= 4; tick++) {
          const fraction = tick / 4
          const pos = bottom - (bottom - top) * fraction
          const at = (1 - fraction) * project(lo) + fraction * project(hi)
          const value = logarithmic ? 10 ** at : at
          ctx.fillText(value.toPrecision(4), left - 4, pos + 4, left - 8)
          if (tick > 0) {
            ctx.strokeStyle = color('--line')
            ctx.beginPath()
            ctx.moveTo(left, pos)
            ctx.lineTo(right, pos)
            ctx.stroke()
          }
        }
      }
      if (right - left > 320) {
        ctx.textAlign = 'center'
        for (let tick = 1; tick < 4; tick++) {
          const value = start + (end - start) * tick / 4
          ctx.fillText(describe(value), x(value), bottom + 16)
        }
      }
      const inks = [color('--chart-ink'), color('--color-info')]
      visible.forEach((curve, curveIndex) => {
        ctx.strokeStyle = inks[curveIndex % inks.length]
        ctx.setLineDash(curveIndex ? [5, 4] : [])
        ctx.lineWidth = 2
        ctx.beginPath()
        let connected = false
        for (const sample of curve) {
          if (sample.value === null) {
            connected = false
            continue
          }
          const px = x(sample.distance_m)
          const py = y(sample.value)
          if (connected) ctx.lineTo(px, py)
          else {
            ctx.moveTo(px - 1, py)
            ctx.lineTo(px, py)
          }
          connected = true
        }
        ctx.stroke()
      })
      ctx.setLineDash([])
      const item = samples[active]
      const px = x(item.distance_m)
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
  }, [active, start, end, from, to, samples, series, logarithmic])
  return (
    <figure className="profile-chart">
      <figcaption>
        <span>Value ({unit}) along the line{logarithmic && ' · Logarithmic scale'}</span>
        <span className="profile-zoom">
          <button type="button" disabled={span <= 2} onClick={zoomIn}>Zoom in</button>
          {limited && <button type="button" onClick={() => setZoom(undefined)}>Reset zoom</button>}
        </span>
      </figcaption>
      {series.length > 1 && (
        <ul className="profile-legend" aria-label="Curves">
          {series.map(({ label }) => <li key={label}>{label}</li>)}
        </ul>
      )}
      <canvas
        ref={canvas}
        role="img"
        aria-label={`Line profile in ${unit} over distance in metres. The samples are available in the table.`}
        onClick={(event) => {
          const rect = event.currentTarget.getBoundingClientRect()
          const relative = event.clientX - rect.left
          const index = Math.round(
            ((relative - inset.x) / (rect.width - inset.x - inset.right)) * span,
          )
          select(from + Math.max(0, Math.min(span, index)))
        }}
      />
    </figure>
  )
}
