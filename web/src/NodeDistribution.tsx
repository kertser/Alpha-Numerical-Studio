import { useEffect, useRef } from 'react'
import type { DistributionAnalysis } from '../../experiments/p2/contracts'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { chartScale, displayUnit, fieldLabel } from './fieldCatalogue'
import { describe } from './ScientificChart'
import type { NodeDistributionReport } from './analysisReport'

export function DistributionForm({ spec, change }: {
  spec: DistributionAnalysis; change: (next: DistributionAnalysis) => void
}) {
  const { field, name } = spec.source
  return <>
    <p>{fieldLabel(field)}{name !== field && ' · ' + name}</p>
    <EngineeringField label="Intervals">
      <select value={spec.bins} onChange={e => change({ ...spec, bins: Number(e.target.value) })}>
        {[5, 10, 16, 20, 32, 50, 64].map(n => <option key={n}>{n}</option>)}
      </select>
    </EngineeringField>
    <EngineeringField label={'Threshold (' + displayUnit(spec.unit) + ')'}>
      <input type="number" step="any" placeholder="Optional" defaultValue={spec.threshold ?? ''}
        onChange={e => change({ ...spec, threshold: e.target.value === '' ? undefined : e.target.valueAsNumber })} />
    </EngineeringField>
    <small>Each node has equal weight. Use Integral and mean for spatial weighting.
      Threshold counts use the original samples, independently of the histogram intervals.</small>
  </>
}

export function DistributionChart({ report, active, choose }: {
  report: NodeDistributionReport; active: number; choose: (value: number) => void
}) {
  const ref = useRef<HTMLCanvasElement>(null)
  const { counts, count, edges, threshold } = report
  const q = report.source.quantity
  const [unit, multiplier] = chartScale(q.unit, Math.max(Math.abs(report.minimum), Math.abs(report.maximum)), report.source.evaluation?.field)
  const value = (sample: number) => describe(sample * multiplier)
  const fraction = (n: number) => n + ' (' + describe(n * 100 / count) + '%)'
  const left = 54, right = 14
  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return
    const render = () => {
      const { width, height } = canvas.getBoundingClientRect()
      if (width < left + right + 12 || height < 60) return
      const ratio = window.devicePixelRatio || 1
      canvas.width = Math.round(width * ratio)
      canvas.height = Math.round(height * ratio)
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
      const css = getComputedStyle(canvas)
      const ink = (key: string) => css.getPropertyValue(key).trim()
      const bottom = height - 26
      const top = 14
      const span = width - left - right
      const step = span / counts.length
      const peak = Math.max(...counts)
      ctx.font = '12px system-ui'
      ctx.textAlign = 'right'
      for (let i = 0; i <= 4; i++) {
        const tick = Math.round(i * peak / 4)
        if (i && tick === Math.round((i - 1) * peak / 4)) continue
        const y = bottom - (bottom - top) * tick / peak
        ctx.fillStyle = ink('--line')
        ctx.fillRect(left, y, span, 1)
        ctx.fillStyle = ink('--muted')
        ctx.fillText(String(tick), left - 5, y + 4, left - 6)
      }
      counts.forEach((v, i) => {
        ctx.fillStyle = ink(active === i ? '--teal' : '--color-info')
        ctx.globalAlpha = active === i ? 1 : .6
        ctx.fillRect(left + step * i, bottom, Math.max(1, step - 1), -(bottom - top) * v / peak)
      })
      ctx.globalAlpha = 1
      ctx.fillStyle = ink('--heading')
      if (edges[0] < edges[edges.length - 1]) {
        ctx.fillText(value(edges[edges.length - 1]), left + span, bottom + 17, span / 2 - 3)
        ctx.textAlign = 'left'
        ctx.fillText(value(edges[0]), left, bottom + 17, span / 2 - 3)
      } else {
        ctx.textAlign = 'center'
        ctx.fillText(value(edges[0]), left + span / 2, bottom + 17)
      }
      if (threshold != null && threshold >= edges[0] && threshold <= edges[edges.length - 1]) {
        const lo = edges[0], hi = edges[edges.length - 1]
        const scale = Math.max(Math.abs(lo), Math.abs(hi)) || 1
        const fraction = lo === hi ? .5 : Number.isFinite(hi - lo)
          ? (threshold - lo) / (hi - lo) : (threshold / scale - lo / scale) / (hi / scale - lo / scale)
        ctx.fillStyle = ink('--heading')
        ctx.fillRect(left + span * fraction - 1, top - 4, 2, bottom - top + 5)
      }
    }
    const obs = new ResizeObserver(render)
    obs.observe(canvas)
    render()
    return () => obs.disconnect()
  }, [report, active, multiplier])
  const interval = '[' + value(edges[active]) + ', ' + value(edges[active + 1]) +
    (active === counts.length - 1 ? '] ' : ') ') + unit
  return <>
    <PropertyFacts rows={[
      ['Nodes', String(count)],
      ['Frequency', q.study === 'freq' ? describe(q.frequency_Hz) + ' Hz' : ''],
      ['Time', q.study === 'time' ? describe(q.time_s) + ' s' : ''],
      ['Mode', q.study === 'eigen' ? String(q.mode) : ''],
      ['Minimum / maximum', value(report.minimum) + ' / ' + value(report.maximum) + ' ' + unit],
      ['Mean / std. deviation', value(report.mean) + ' / ' + value(report.deviation) + ' ' + unit],
      ['RMS', report.rms == null ? '' : value(report.rms) + ' ' + unit],
      ['P5 / P50 / P95', report.quantiles.map(value).join(' / ') + ' ' + unit],
      ['Threshold', threshold == null ? '' : value(threshold) + ' ' + unit],
      ['Below / equal / above', threshold == null ? '' :
        [report.below!, report.equal!, report.above!].map(fraction).join(' / ')],
    ]} />
    <figure className="profile-chart">
      <figcaption>Nodes by interval ({unit})</figcaption>
      <canvas ref={ref} role="img" aria-label="Nodal histogram" onClick={e => {
        const box = e.currentTarget.getBoundingClientRect()
        const index = Math.floor((e.clientX - box.left - left) / (box.width - left - right) * counts.length)
        if (index >= 0 && index < counts.length) choose(index)
      }} />
    </figure>
    <label className="analysis-cursor">Interval
      <input type="range" min={0} max={counts.length - 1} value={active} aria-valuetext={interval}
        onChange={e => choose(e.target.valueAsNumber)} />
    </label>
    <output>{interval} · {counts[active]} nodes · {describe(100 * counts[active] / count)}%</output>
    <p>{report.method}</p>
  </>
}
