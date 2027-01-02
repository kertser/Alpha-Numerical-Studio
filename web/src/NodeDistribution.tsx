import { useEffect, useRef, useState } from 'react'
import type { DistributionAnalysis } from '../../experiments/p2/contracts'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { chartScale, displayUnit, fieldLabel } from './fieldCatalogue'
import { describe } from './ScientificChart'
import { distributionIntervals, type DistributionReport } from './analysisReport'

function domainNumbers(text: string): DistributionAnalysis['domains'] {
  if (!text.trim()) return undefined
  if (!/^[1-9]\d*(?:[ ,]+[1-9]\d*)*$/.test(text.trim())) return null
  const selected = text.trim().split(/[ ,]+/).map(Number)
  if (selected.length <= 64 && selected.every(Number.isSafeInteger) && new Set(selected).size === selected.length) {
    const [first, ...rest] = selected
    return [first, ...rest]
  }
  return null
}

export function DistributionForm({ spec, change }: {
  spec: DistributionAnalysis; change: (next: DistributionAnalysis) => void
}) {
  const { field, name } = spec.source
  const [domains, editDomains] = useState(() => spec.domains?.join(', ') ?? '')
  const domainInput = useRef<HTMLInputElement>(null)
  const selected = domainNumbers(domains)
  const valid = selected !== null
  useEffect(() => domainInput.current?.setCustomValidity(valid ? '' : 'Enter distinct positive domain IDs.'), [spec.weight, valid])
  return <>
    <p>{fieldLabel(field)}{name !== field && ' · ' + name}</p>
    <EngineeringField label="Weight by">
      <select value={spec.weight ?? 'nodes'} onChange={e => {
        const spatial = e.target.value === 'spatial'
        change({...spec, weight: spatial ? 'spatial' : undefined, domains: spatial ? selected ?? undefined : undefined})
      }}>
        <option value="nodes">Nodes</option>
        <option value="spatial">Area or volume</option>
      </select>
    </EngineeringField>
    {spec.weight === 'spatial' && <EngineeringField label="Domains" hint="Enter domain IDs separated by commas. Leave blank for all domains with this field.">
      <input ref={domainInput} value={domains} onChange={e => {
        const next = domainNumbers(e.currentTarget.value)
        editDomains(e.currentTarget.value)
        if (next !== null) change({...spec, domains: next})
      }} />
    </EngineeringField>}
    <EngineeringField label="Intervals">
      <select value={spec.bins} onChange={e => change({ ...spec, bins: Number(e.target.value) })}>
        {[5, 10, 16, 20, 32, 50, 64].map(n => <option key={n}>{n}</option>)}
      </select>
    </EngineeringField>
    <EngineeringField label={'Threshold (' + displayUnit(spec.unit) + ')'}>
      <input type="number" step="any" placeholder="Optional" defaultValue={spec.threshold ?? ''}
        onChange={e => change({ ...spec, threshold: e.target.value === '' ? undefined : e.target.valueAsNumber })} />
    </EngineeringField>
    <small>{spec.weight === 'spatial'
      ? 'Integrate the linearized field on the fixed mesh. Use planar area in 2D and full volume for a revolved or 3D model.'
      : 'Each node has equal weight. Threshold counts use the original samples.'}</small>
  </>
}

export function IntervalHistogram({ edges, intervals, total, measure, shares, label, accessibleLabel, unit, multiplier,
  threshold, active, choose }: {
  edges: number[]; intervals: number[]; total: number; measure: string; shares: boolean; label: string;
  accessibleLabel: string; unit: string; multiplier: number; threshold?: number | null;
  active: number; choose: (interval: number) => void
}) {
  const ref = useRef<HTMLCanvasElement>(null)
  const selected = Math.max(0, Math.min(active, intervals.length - 1))
  const value = (sample: number) => describe(sample * multiplier)
  const fraction = (n: number) => describe(n) + ' ' + measure + ' (' + describe(n * 100 / total) + '%)'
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
      const counts = shares ? intervals.map(amount => 100 * amount / total) : intervals
      const step = span / counts.length
      const peak = Math.max(...counts)
      ctx.font = '12px system-ui'
      ctx.textAlign = 'right'
      for (let i = 0; i <= 4; i++) {
        const tick = shares ? i * peak / 4 : Math.round(i * peak / 4)
        if (!shares && i && tick === Math.round((i - 1) * peak / 4)) continue
        const y = bottom - (bottom - top) * tick / peak
        ctx.fillStyle = ink('--line')
        ctx.fillRect(left, y, span, 1)
        ctx.fillStyle = ink('--muted')
        ctx.fillText(shares ? Number(tick.toPrecision(3)) + '%' : String(tick), left - 5, y + 4, left - 6)
      }
      counts.forEach((v, i) => {
        ctx.fillStyle = ink(selected === i ? '--teal' : '--color-info')
        ctx.globalAlpha = selected === i ? 1 : .6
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
  }, [edges, intervals, total, threshold, shares, selected, multiplier])
  const interval = '[' + value(edges[selected]) + ', ' + value(edges[selected + 1]) +
    (selected === intervals.length - 1 ? '] ' : ') ') + unit
  return <>
    <figure className="profile-chart">
      <figcaption>{label} by interval ({unit})</figcaption>
      <canvas ref={ref} role="img" aria-label={accessibleLabel} onClick={e => {
        const box = e.currentTarget.getBoundingClientRect()
        const index = Math.floor((e.clientX - box.left - left) / (box.width - left - right) * intervals.length)
        if (index >= 0 && index < intervals.length) choose(index)
      }} />
    </figure>
    <label className="analysis-cursor">Interval
      <input type="range" min={0} max={intervals.length - 1} value={selected} aria-valuetext={interval}
        onChange={e => choose(e.target.valueAsNumber)} />
    </label>
    <output>{interval} · {fraction(intervals[selected])}</output>
  </>
}

export function DistributionChart({ report, active, choose }: {
  report: DistributionReport; active: number; choose: (value: number) => void
}) {
  const { edges, threshold } = report
  const basis = distributionIntervals(report)
  const q = report.source.quantity
  const [unit, multiplier] = chartScale(q.unit, Math.max(Math.abs(report.minimum), Math.abs(report.maximum)), report.source.evaluation?.field)
  const value = (sample: number) => describe(sample * multiplier)
  const fraction = (n: number) => describe(n) + ' ' + basis.unit + ' (' + describe(n * 100 / basis.total) + '%)'
  const measureLabel = report.spatial?.revolved ? 'Revolved volume' : basis.unit === 'm²' ? 'Area' : 'Volume'
  return <>
    <PropertyFacts rows={[
      [report.spatial ? measureLabel : 'Nodes', report.spatial ? `${describe(basis.total)} ${basis.unit}` : String(basis.total)],
      ['Domains', report.spatial?.domains.join(', ') ?? ''],
      ['Frequency', q.study === 'freq' ? describe(q.frequency_Hz) + ' Hz' : ''],
      ['Time', q.study === 'time' ? describe(q.time_s) + ' s' : ''],
      ['Mode', q.study === 'eigen' ? String(q.mode) : ''],
      ['Minimum / maximum', value(report.minimum) + ' / ' + value(report.maximum) + ' ' + unit],
      ['Mean / std. deviation', value(report.mean) + ' / ' + value(report.deviation) + ' ' + unit],
      ['RMS', report.rms == null ? '' : value(report.rms) + ' ' + unit],
      ['P5 / P50 / P95', report.quantiles.map(value).join(' / ') + ' ' + unit],
      ['Threshold', threshold == null ? '' : value(threshold) + ' ' + unit],
      ['Below / equal / above', threshold == null ? '' :
        [basis.below!, basis.equal!, basis.above!].map(fraction).join(' / ')],
    ]} />
    <IntervalHistogram {...{ edges, active, choose, threshold, unit, multiplier }} intervals={basis.intervals}
      total={basis.total} measure={basis.unit} shares={!!report.spatial} label={report.spatial ? measureLabel : 'Nodes'}
      accessibleLabel={report.spatial ? measureLabel + ' histogram' : 'Nodal histogram'} />
    <p>{report.method}</p>
  </>
}
