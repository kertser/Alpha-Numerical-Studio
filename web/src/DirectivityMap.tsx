import { useLayoutEffect, useRef } from 'react'
import { rgba, transfer } from './colors'
import type { DirectivityReport } from './analysisReport'
import { describe } from './ScientificChart'

const palette = rgba(transfer('Viridis', undefined, 0, 1).stops)
const label = (value: number) => String(Number(value.toPrecision(5)))
const fraction = (values: number[]) =>
  values.map((v) => (v - values[0]) / (values[values.length - 1] - values[0]))
const edges = (centers: number[]) => [0, ...centers.slice(1).map((v, i) => (v + centers[i]) / 2), 1]
const bin = (bounds: number[], t: number) =>
  Math.max(
    0,
    bounds.findLastIndex((v) => v <= t),
  )

export function DirectivityMap({
  report,
  active,
  select,
}: {
  report: DirectivityReport
  active: number
  select: (index: number) => void
}) {
  const ref = useRef<HTMLCanvasElement>(null)
  const { angles_deg: angles, spectra, settings } = report
  const frame = Math.floor(active / angles.length)
  const direction = active % angles.length
  const current = spectra[frame]
  const linear = settings.normalization === 'pressure'
  const frequencies = spectra.map((s) => s.frequency_Hz)
  const log = settings.log_frequency
  const fx = fraction(log ? frequencies.map(Math.log) : frequencies)
  const fy = fraction(angles)
  const xs = edges(fx),
    ys = edges(fy)
  const values = spectra.flatMap((s) => (linear ? s.pressure_Pa : s.relative_dB))
  const valid = values.filter((v) => v !== null)
  // A nearly omnidirectional source must not look highly directional due to roundoff.
  const min = linear ? 0 : Math.min(-3, ...valid)
  const max = linear ? Math.max(1e-30, ...valid) : Math.max(0, ...valid)
  const left = 59,
    right = 16,
    top = 32,
    height = 224,
    total = height + 93
  useLayoutEffect(() => {
    const canvas = ref.current!
    function draw() {
      const ctx = canvas.getContext('2d')
      const w = canvas.clientWidth
      if (!ctx || w <= left + right) return
      const width = w - left - right
      const scale = Math.min(3, devicePixelRatio || 1)
      canvas.width = Math.round(w * scale)
      canvas.height = Math.round(total * scale)
      ctx.scale(scale, scale)
      ctx.fillStyle = 'white'
      ctx.fillRect(0, 0, w, total)
      const x = (u: number) => left + Math.round(u * width)
      const y = (v: number) => top + Math.round((1 - v) * height)
      const color = (t: number) => {
        const k = 4 * Math.round(1023 * t)
        return 'rgb(' + palette[k] + ',' + palette[k + 1] + ',' + palette[k + 2] + ')'
      }
      for (let i = 0; i < fx.length; i++)
        for (let j = 0; j < fy.length; j++) {
          const v = values[i * fy.length + j]
          ctx.fillStyle = v == null ? '#d3dbe2' : color((v - min) / (max - min))
          ctx.fillRect(x(xs[i]), y(ys[j + 1]), x(xs[i + 1]) - x(xs[i]), y(ys[j]) - y(ys[j + 1]))
        }
      ctx.font = '12px system-ui'
      ctx.fillStyle = '#16334c'
      ctx.textAlign = 'right'
      for (let i = 0; i <= 4; i++) {
        const angle = angles[0] + ((angles[angles.length - 1] - angles[0]) * i) / 4
        ctx.fillText(label(angle) + '°', left - 6, y(i / 4) + 4, left - 9)
      }
      let previous = -Infinity
      for (const [i, position] of fx.entries()) {
        const pixel = x(position)
        ctx.fillRect(pixel, y(0), 1, 5)
        const end = i === fx.length - 1
        if (!end && (pixel - previous < 86 || (i && x(1) - pixel < 86))) continue
        ctx.textAlign = end ? 'right' : i ? 'center' : 'left'
        ctx.fillText(label(frequencies[i]), pixel, y(0) + 18, Math.min(74, width / 2 - 3))
        previous = pixel
      }
      ctx.textAlign = 'center'
      ctx.fillText(log ? 'Frequency (Hz) · log' : 'Frequency (Hz)', x(0.5), y(0) + 39)
      const legend = Math.min(176, width * 0.44)
      for (let i = 0; i < legend; i++) {
        ctx.fillStyle = color(i / legend)
        ctx.fillRect(x(0.5) - legend / 2 + i, 10, 1, 10)
      }
      ctx.fillStyle = '#16334c'
      ctx.textAlign = 'right'
      ctx.fillText(label(min), x(0.5) - legend / 2 - 6, 20)
      ctx.textAlign = 'left'
      ctx.fillText(label(max) + (linear ? ' Pa' : ' dB'), x(0.5) + legend / 2 + 6, 20)
      for (const [stroke, size] of [
        ['white', 4],
        ['#112c45', 2],
      ] as const) {
        ctx.strokeStyle = stroke
        ctx.lineWidth = size
        ctx.beginPath()
        ctx.arc(x(fx[frame]), y(fy[direction]), 5, 0, 2 * Math.PI)
        ctx.stroke()
      }
    }
    const resize = new ResizeObserver(draw)
    resize.observe(canvas)
    draw()
    return () => resize.disconnect()
  }, [report, active])
  return (
    <>
      <canvas
        ref={ref}
        aria-label="Exterior pressure by frequency and angle"
        className="directivity-map"
        style={{ height: total }}
        onClick={(e) => {
          const box = e.currentTarget.getBoundingClientRect()
          const u = (e.clientX - box.left - left) / (box.width - left - right)
          const v = 1 - (e.clientY - box.top - top) / height
          if (u < 0 || u > 1 || v < 0 || v > 1) return
          select(Math.min(fx.length - 1, bin(xs, u)) * angles.length + Math.min(fy.length - 1, bin(ys, v)))
        }}
      />
      <div className="analysis-chart-tools">
        <label>
          Frequency
          <input
            type="range"
            min={0}
            max={spectra.length - 1}
            value={frame}
            aria-valuetext={current.frequency_Hz + ' Hz'}
            onChange={(e) => select(e.target.valueAsNumber * angles.length + direction)}
          />
        </label>
        <label>
          Angle
          <input
            type="range"
            min={0}
            max={angles.length - 1}
            value={direction}
            aria-valuetext={angles[direction] + '°'}
            onChange={(e) => select(frame * angles.length + e.target.valueAsNumber)}
          />
        </label>
        <output>
          {describe(current.frequency_Hz)} Hz · {describe(angles[direction])}° ·{' '}
          {describe(current.pressure_Pa[direction])} Pa
          {!linear && (values[active] == null ? ' · Undefined' : ' · ' + describe(values[active]) + ' dB')}
        </output>
      </div>
      <small>
        Nearest recorded angle and frequency
        {valid.length < values.length && ' · Grey indicates undefined levels'}
      </small>
    </>
  )
}
