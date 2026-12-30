import { useLayoutEffect, useRef } from 'react'
import type { SeriesReport } from './analysisReport'
import { describe } from './ScientificChart'
import { pickPhasor, polarPoints } from './phasorPlot'

export function PolarResponse({ report, active, select }: {
  report: SeriesReport; active: number; select: (index: number) => void
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const points = useRef<ReturnType<typeof polarPoints>['points']>([])
  const unit = report.source.quantity.unit
  const sample = report.samples[active]
  const value = sample.complex
  const title = [report.phasor_axis?.toUpperCase(), 'Peak amplitude', '(' + unit + ')'].filter(Boolean).join(' ')
  const current = describe(sample.coordinate) + ' Hz'
  const detail = value ? describe(value.amplitude) + ' ' + unit + '   ∠ ' +
    (value.phase == null ? 'undefined' : describe(value.phase) + '°') : sample.issue

  useLayoutEffect(() => {
    const el = canvas.current!
    const draw = () => {
      const width = el.clientWidth, height = el.clientHeight
      if (!width || !height) return
      const dpr = window.devicePixelRatio
      el.width = Math.round(width * dpr)
      el.height = Math.round(height * dpr)
      const ctx = el.getContext('2d')!
      ctx.scale(dpr, dpr)
      ctx.fillStyle = '#fff'
      ctx.fillRect(0, 0, width, height)
      const cx = width / 2, cy = height / 2 + 1
      const radius = Math.max(1, Math.min(cx - 40, cy - 50))
      const plot = polarPoints(report.samples, cx, cy, radius)
      points.current = plot.points
      function line(x: number, y: number) {
        ctx.beginPath()
        ctx.moveTo(cx, cy)
        ctx.lineTo(x, y)
        ctx.stroke()
      }
      function circle(x: number, y: number, r: number) {
        ctx.beginPath()
        ctx.arc(x, y, r, 0, Math.PI * 2)
      }
      ctx.font = '12px system-ui, sans-serif'
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillStyle = '#294358'
      ctx.strokeStyle = '#c9d7df'
      for (let i = 1; i <= 4; i++) {
        circle(cx, cy, radius * i / 4)
        ctx.stroke()
      }
      const step = radius < 110 ? 90 : 45
      for (let deg = -180 + step; deg <= 180; deg += step) {
        const t = deg * Math.PI / 180
        const dx = Math.cos(t), dy = -Math.sin(t)
        ctx.strokeStyle = deg % 90 ? '#dce5eb' : '#879dae'
        line(cx + radius * dx, cy + radius * dy)
        ctx.fillText(deg + '°', cx + (radius + 20) * dx, cy + (radius + 14) * dy)
      }
      if (plot.limit) {
        for (let i = radius < 130 ? 2 : 1; i <= 4; i += radius < 130 ? 2 : 1) {
          const label = describe(plot.limit * i / 4)
          const y = cy - radius * i / 4 + 9
          ctx.textAlign = 'right'
          ctx.fillText(label, cx - 5, y)
        }
      }
      const focus = plot.points[active]
      if (focus) {
        ctx.strokeStyle = '#b65012'
        ctx.lineWidth = 1.8
        line(focus.x, focus.y)
      }
      ctx.lineWidth = 1.5
      for (const point of plot.points) {
        if (!point) continue
        circle(point.x, point.y, 4.3)
        ctx.fillStyle = '#007871'
        ctx.fill()
        ctx.strokeStyle = 'white'
        ctx.stroke()
      }
      if (focus) {
        circle(focus.x, focus.y, 6)
        ctx.fillStyle = '#b65012'
        ctx.fill()
        ctx.strokeStyle = '#fff'
        ctx.stroke()
        circle(focus.x, focus.y, 8)
        ctx.strokeStyle = '#b65012'
        ctx.stroke()
      }
      ctx.font = '600 13px system-ui, sans-serif'
      ctx.textAlign = 'left'
      ctx.fillStyle = '#16364b'
      ctx.fillText(title, 10, 16, width * .6)
      ctx.textAlign = 'right'
      ctx.fillStyle = '#a2430b'
      ctx.fillText(current, width - 10, 16, width * .34)
      ctx.textAlign = 'center'
      ctx.fillText(detail || 'Unavailable', cx, height - 15, width - 12)
    }
    draw()
    const observer = new ResizeObserver(draw)
    observer.observe(el)
    return () => observer.disconnect()
  }, [report, active, title, current, detail])

  return <canvas className="polar-response" ref={canvas} role="img"
    aria-label={`Polar frequency response · ${title} · ${current} · ${detail}`}
    onClick={event => {
      const box = event.currentTarget.getBoundingClientRect()
      const index = pickPhasor(points.current, event.clientX - box.left, event.clientY - box.top, active)
      if (index !== -1) select(index)
    }} />
}
