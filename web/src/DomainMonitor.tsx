import { useState } from 'react'
import { download } from './api'
import { displayUnit } from './fieldCatalogue'
import { describe, XYChart } from './ScientificChart'
import { PropertyFacts } from './EngineeringForm'

export type History = [number, number, number, number][]
export type Sampling = {
  field: 'temperature' | 'pressure' | 'concentration'
  unit: string
  count: number
  interval_s: number
  measure: 'area' | 'volume'
  revolved?: true
}

export function DomainMonitor({ plan, rows, live, run }: {
  plan: Sampling
  rows: History
  live: boolean
  run: string
}) {
  const [selected, select] = useState<number>()
  const active = Math.min(selected ?? rows.length - 1, rows.length - 1)
  const title = plan.field[0].toUpperCase() + plan.field.slice(1)
  const [time, low, mean, high] = rows[active]
  const unit = displayUnit(plan.unit)
  const series = ['Min', 'Mean', 'Max'].map((label, i) => ({
    label, samples: rows.map(row => ({ coordinate: row[0], value: row[i + 1] })),
  }))
  function save() {
    const names = ['nodal_min', plan.measure + '_mean', 'nodal_max'].map(n => n + ' [' + plan.unit + ']')
    const data = plan.revolved ? rows.map(row => [...row, true]) : rows
    const csv = [['time [s]', ...names, ...(plan.revolved ? ['revolved'] : [])], ...data]
      .map(row => row.join(',')).join('\r\n')
    download(new Blob([csv], { type: 'text/csv' }), plan.field + '-monitor-' + run + '.csv')
  }
  return (
    <details open={live} className="domain-monitor">
      <summary>{title} monitor · {rows.length}/{plan.count} steps</summary>
      {live && <small>Provisional solver values · awaiting verification</small>}
      {rows.length > 1 && <XYChart series={series} label={title + ' monitor'} ordinate={title}
        active={active} select={select} unit={unit} logarithmic={false} argument="Time" argumentUnit="s" />}
      <PropertyFacts rows={[
        ['Time', describe(time) + ' s'],
        [plan.revolved ? 'Revolved volume mean' : plan.measure === 'volume' ? 'Volume mean' : 'Area mean',
          describe(mean) + ' ' + unit],
        ['Nodal min', describe(low) + ' ' + unit],
        ['Nodal max', describe(high) + ' ' + unit],
      ]} />
      {live && selected != null && <button type="button" onClick={() => select(undefined)}>Follow latest step</button>}
      {!live && <button type="button" onClick={save}>Export monitor CSV</button>}
    </details>
  )
}
