import { useState } from 'react'
import { download } from './api'
import { csvCell } from './analysisReport'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { describe, XYChart } from './ScientificChart'

export type HeatMonitorPlan = {
  tag: string; label: string; boundaries: number[]; index: number; count: number; interval_s: number; unit: 'W' | 'W/m'
  revolved?: boolean
}
export type HeatSamples = [number, number][]
export type HeatMonitorArchive = HeatMonitorPlan & { samples: HeatSamples; checksum: string }

export function BoundaryHeatSetup({ choices, repair }: {
  choices: { node: string; label: string; selected: boolean }[]; repair?: boolean
}) {
  const [selected, choose] = useState(choices.filter(item => item.selected).map(item => item.node))
  return <fieldset className="engineering-form">
    <legend>Boundary heat monitors</legend>
    <small>Record signed heat reactions on prescribed-temperature boundaries at every solver step.</small>
    {repair && <p role="alert">A saved boundary assignment changed. Apply the selection again to update the monitors.</p>}
    {choices.length ? choices.map(item => <label key={item.node}>
      <input type="checkbox" name="heat-monitor" value={item.node} checked={selected.includes(item.node)}
        disabled={!selected.includes(item.node) && selected.length >= 4}
        onChange={e => choose(e.target.checked ? [...selected, item.node] : selected.filter(id => id !== item.node))} />
      {item.label}
    </label>) : <small>Assign an exterior temperature condition to add a monitor.</small>}
  </fieldset>
}

export function BoundaryHeatMonitor({ plans, archived, progress, live, source, analyze }: {
  plans: HeatMonitorPlan[]; archived?: HeatMonitorArchive[]; progress?: Record<string, HeatSamples>; live: boolean;
  source: { run: string; revision: number; artifact?: string }
  analyze?: (plan: HeatMonitorPlan, quantity: 'power' | 'energy') => void
}) {
  const [selection, select] = useState<number>()
  const [quantity, setQuantity] = useState<'rate' | 'energy'>('rate')
  const rows = plans.flatMap(plan => {
    const verified = archived?.find(item => item.tag === plan.tag)
    const samples = verified?.samples ?? progress?.[plan.tag]
    if (!samples?.length) return []
    let energy = 0
    return [{ plan, verified, samples: samples.map(([time, rate], index) => {
      const previous = samples[index - 1]
      if (previous) energy += (rate/2 + previous[1]/2) * (time - previous[0])
      return { time, rate, energy }
    }) }]
  })
  if (!rows.length) return null
  const length = Math.max(...rows.map(row => row.samples.length))
  const active = Math.min(selection ?? length - 1, length - 1)
  const unit = quantity === 'rate' ? plans[0].unit : plans[0].unit === 'W' ? 'J' : 'J/m'
  const title = quantity === 'rate' ? 'Outward heat rate' : 'Cumulative outward heat'
  function exportHistory() {
    const revolved = plans.some(plan => plan.revolved)
    const header = ['run','revision','artifact_sha256','history_sha256','condition','boundaries','time_s',
      'heat_rate','rate_unit','cumulative_heat','energy_unit', ...(revolved ? ['revolved'] : [])]
    const csv = [header, ...rows.flatMap(({plan, verified, samples}) => samples.map(({time, rate, energy}) =>
      [source.run, source.revision, source.artifact, verified?.checksum, plan.label, plan.boundaries.join(' '), time,
        rate, plan.unit, energy, plan.unit === 'W' ? 'J' : 'J/m', ...(revolved ? [!!plan.revolved] : [])]))]
      .map(row => row.map(csvCell).join(',')).join('\r\n')
    download(new Blob([csv], {type:'text/csv'}), `${source.run}-boundary-heat-monitors.csv`)
  }
  return <details open={live} className="domain-monitor">
    <summary>Boundary heat monitors · {length}/{plans[0].count} steps</summary>
    {live && <small>Provisional solver values · awaiting verification</small>}
    <EngineeringField label="Heat monitor quantity">
      <select value={quantity} onChange={e => setQuantity(e.target.value === 'energy' ? 'energy' : 'rate')}>
        <option value="rate">Outward heat rate</option>
        <option value="energy">Cumulative outward heat</option>
      </select>
    </EngineeringField>
    {length > 1 && <XYChart series={rows.map(({plan, samples}) => ({label:plan.label,
      samples:samples.map(sample => ({coordinate:sample.time, value:sample[quantity]}))}))}
      label="Boundary heat history" ordinate={title} argument="Time" argumentUnit="s" unit={unit}
      active={active} select={select} logarithmic={false} />}
    <PropertyFacts rows={rows.map(({plan,samples}) => [plan.label, samples[active]
      ? `${describe(samples[active][quantity])} ${unit} · ${describe(samples[active].time)} s` : 'Awaiting this step'])} />
    <small>{plans[0].revolved && 'Full revolution. '}Positive heat leaves the model. Cumulative heat starts at the first recorded step.</small>
    {live && selection != null && <button type="button" onClick={() => select(undefined)}>Follow latest step</button>}
    {!live && archived && <div className="engineering-actions">
      <button type="button" onClick={exportHistory}>Export boundary heat CSV</button>
      {analyze && rows.map(({plan}) => <button type="button" key={plan.tag}
        onClick={() => analyze(plan, quantity === 'rate' ? 'power' : 'energy')}>Analyze {plan.label}…</button>)}
    </div>}
  </details>
}
