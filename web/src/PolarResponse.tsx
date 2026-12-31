import { useLayoutEffect, useRef } from 'react'
import type { Profile, SeriesReport } from './analysisReport'
import { displayUnit } from './fieldCatalogue'
import { describe, reading } from './ScientificChart'
import { pickPhasor, polarPoints } from './phasorPlot'

type Cursor = {active: number; select: (index: number) => void}

export function PolarResponse({ report, active, select }: {
  report: SeriesReport; active: number; select: (index: number) => void
}) {
  const unit = displayUnit(report.source.quantity.unit)
  const sample = report.samples[active]
  const value = sample.complex
  const title = [report.phasor_axis?.toUpperCase(), 'Peak amplitude', '(' + unit + ')'].filter(Boolean).join(' ')
  const current = describe(sample.coordinate) + ' Hz'
  const detail = value ? describe(value.amplitude) + ' ' + unit + '   ∠ ' +
    (value.phase == null ? 'undefined' : describe(value.phase) + '°') : sample.issue

  return <PolarCanvas samples={report.samples} label="Polar frequency response" title={title}
    current={current} detail={detail} active={active} select={select} />
}

export function PolarProfile({ profile, active, select }: Cursor & {profile: Profile}) {
  const unit = displayUnit(profile.source.quantity.unit)
  const { value, angle_deg } = profile.samples[active]
  const samples = profile.samples.map(({ value, angle_deg }) => {
    if (value === null || angle_deg === undefined) return {}
    const angle = angle_deg * Math.PI / 180
    return { complex: { real: value * Math.cos(angle), imaginary: value * Math.sin(angle) } }
  })
  const metric = profile.source.quantity.field === 'scattered_pressure_amplitude' ? 'Scattered pressure' :
    profile.source.quantity.field === 'exterior_pressure_amplitude' ? 'Exterior pressure' : 'Value'
  return <PolarCanvas samples={samples} positiveAngles={profile.arc!.start_deg >= 0} label="Polar field profile" title={profile.arc!.plane.toUpperCase() + ' · ' + metric + ' (' + unit + ')'}
    current={describe(angle_deg!) + '°'} detail={value === null ? 'Outside the field' : reading(value, unit)}
    active={active} select={select} connect />
}

function PolarCanvas({ samples, label, title, current, detail, active, select, connect, positiveAngles }: Cursor & {
  samples: Parameters<typeof polarPoints>[0]; label: string; title: string; current: string; detail: string | null; connect?: boolean; positiveAngles?: boolean
}) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const points = useRef<ReturnType<typeof polarPoints>['points']>([])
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
      const cx = width / 2, cy = height / 2 + 10
      const radius = Math.max(1, Math.min(cx - 40, cy - 65))
      const plot = polarPoints(samples, cx, cy, radius)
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
        ctx.fillText((positiveAngles && deg < 0 ? deg + 360 : deg) + '°', cx + (radius + 20) * dx, cy + (radius + 14) * dy)
      }
      if (plot.limit) {
        ctx.fillText('Radius 0–' + describe(plot.limit) + ' · ' + describe(plot.limit / 4) + ' per ring',
          cx, 34, width - 20)
      }
      if (connect) {
        ctx.beginPath()
        ctx.strokeStyle = '#007871'
        ctx.lineWidth = 1.6
        plot.points.forEach((p, i) => {
          if (!p) return
          if (plot.points[i-1]) ctx.lineTo(p.x, p.y)
          else ctx.moveTo(p.x, p.y)
        })
        ctx.stroke()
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
        circle(point.x, point.y, connect ? 2.2 : 4.3)
        ctx.fillStyle = '#007871'
        ctx.fill()
        ctx.strokeStyle = 'white'
        if (!connect) ctx.stroke()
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
  }, [samples, active, title, current, detail, connect, positiveAngles])

  return <canvas className="polar-response" ref={canvas} role="img"
    aria-label={`${label} · ${title} · ${current} · ${detail}`}
    onClick={event => {
      const box = event.currentTarget.getBoundingClientRect()
      const index = pickPhasor(points.current, event.clientX - box.left, event.clientY - box.top, active)
      if (index !== -1) select(index)
    }} />
}
