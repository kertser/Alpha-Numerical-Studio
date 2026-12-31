import { useEffect, useState } from 'react'
import type { FoamFlowAnalysis } from '../../experiments/p2/contracts'
import { explain, type Client } from './api'
import { EngineeringField } from './EngineeringForm'
import type { Job } from './Science'

type Port = { boundary: number; label: string | null }
export type FoamFlowDraft = Omit<FoamFlowAnalysis, 'boundaries'> & { boundaries: number[] }

export function FoamFlowForm({ client, spec, change }: {
  client: Client
  spec: FoamFlowDraft
  change: (spec: FoamFlowDraft) => void
}) {
  const [ports, setPorts] = useState<Port[]>()
  const [issue, setIssue] = useState('')
  const run = spec.source.run
  useEffect(() => {
    const request = new AbortController()
    setPorts(undefined)
    setIssue('')
    client.query<Job>({ op: 'run', run }, request.signal).then(({ result }) => {
      if (!request.signal.aborted) setPorts(result?.foam?.flow_balance?.boundaries ?? [])
    }).catch(error => { if (!request.signal.aborted) setIssue(explain(error)) })
    return () => request.abort()
  }, [client, run])
  if (issue) return <p role="alert">{issue}</p>
  if (!ports) return <p role="status">Reading native boundary selections…</p>
  if (!ports.length) return <p role="alert">This archive has no native boundary history.</p>
  const label = (port: Port) => port.label ? port.label + ' · ' + port.boundary : 'Boundary ' + port.boundary
  const selected = spec.boundaries
  const select = (position: number, id: number) => {
    const boundaries = [...selected]
    const previous = boundaries[position]
    const index = boundaries.indexOf(id)
    boundaries[position] = id
    if (index >= 0 && index !== position) boundaries[index] = previous
    change({ ...spec, boundaries })
  }
  const options = ports.map(port => <option key={port.boundary} value={port.boundary}>{label(port)}</option>)
  return <>
    <EngineeringField label="Boundary quantity">
      <select value={spec.quantity} onChange={event => {
        const quantity = event.target.value as FoamFlowAnalysis['quantity']
        const first = selected[0] ?? ports[0].boundary
        const second = selected[1] ?? ports.find(port => port.boundary !== first)?.boundary
        change({ ...spec, quantity, boundaries: quantity === 'pressure-drop' && second !== undefined
          ? [first, second] : quantity === 'flow' && selected.length ? selected : [first] })
      }}>
        <option value="flow">Signed flow</option>
        <option value="pressure">Area-mean static pressure</option>
        {ports.length > 1 && <option value="pressure-drop">Static pressure drop</option>}
      </select>
    </EngineeringField>
    {spec.quantity === 'flow' ? <fieldset className="engineering-form">
      <legend>Open boundaries</legend>
      {ports.map(port => <label key={port.boundary}>
        <input type="checkbox" checked={selected.includes(port.boundary)} onChange={event =>
          change({ ...spec, boundaries: event.target.checked ? [...selected, port.boundary]
            : selected.filter(id => id !== port.boundary) })} /> {label(port)}
      </label>)}
      <small>The signed flow sums the selected boundaries. Positive values leave the domain.</small>
    </fieldset> : <>
      <EngineeringField label={spec.quantity === 'pressure-drop' ? 'Pressure at' : 'Boundary'}>
        <select value={selected[0]} onChange={event => select(0, Number(event.target.value))}>{options}</select>
      </EngineeringField>
      {spec.quantity === 'pressure-drop' && <EngineeringField label="Minus pressure at">
        <select value={selected[1]} onChange={event => select(1, Number(event.target.value))}>{options}</select>
      </EngineeringField>}
    </>}
  </>
}
