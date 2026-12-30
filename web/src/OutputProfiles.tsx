import { useState } from 'react'
import { EngineeringField } from './EngineeringForm'
import { outputGrids } from './outputGrid'

export function OutputProfiles({ interval, frames, substeps, enabled, moving }: {
  interval: string; frames: number; substeps: number; enabled: boolean; moving: boolean
}) {
  const [custom, edit] = useState({ interval, frames: String(frames), substeps: String(substeps) })
  const [profile, choose] = useState('Custom')
  const options = enabled ? outputGrids(interval, frames, substeps) : []
  const preset = options.find(option => option.label === profile)
  const grid = preset ?? custom
  return <>
    {enabled && <>
      <EngineeringField label="Field output profile">
        <select value={profile} onChange={e => choose(e.target.value)}>
          <option>Custom</option>
          {options.map(o => <option key={o.label} value={o.label}>{o.label} · {o.frames} frames</option>)}
        </select>
      </EngineeringField>
      <small>Presets keep the submitted duration and all {frames * substeps} solver steps. Choose Custom to edit.</small>
    </>}
    <EngineeringField label="Output interval" hint="Use a time expression, for example 0.1[s].">
      <input required name="interval" readOnly={!!preset} value={grid.interval}
        onChange={e => edit({...custom, interval: e.target.value})} />
    </EngineeringField>
    <EngineeringField label="Number of intervals">
      <input required name="outputs" type="number" min={1} max={moving ? 63 : 64} readOnly={!!preset}
        value={grid.frames} onChange={e => edit({...custom, frames: e.target.value})} />
    </EngineeringField>
    <EngineeringField label="Substeps per interval">
      <input required name="substeps" type="number" min={1} max={32} readOnly={!!preset}
        value={grid.substeps} onChange={e => edit({...custom, substeps: e.target.value})} />
    </EngineeringField>
  </>
}
