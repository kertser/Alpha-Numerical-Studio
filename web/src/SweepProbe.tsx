import { useState } from 'react'
import type { SweepPointProbe } from '../../experiments/p2/contracts'
import { Position, useCoordinateUnit, type LengthUnit } from './CoordinateFields'
import { EngineeringField } from './EngineeringForm'
import { fieldLabel, displayUnit } from './fieldCatalogue'
import type { ProbeField } from './sweepData'

const labels = { value: 'Value', magnitude: 'Vector norm', x: 'X component', y: 'Y component',
  z: 'Z component', amplitude: 'Amplitude', rms: 'RMS' }

export function SweepProbe({ fields, applied, busy, apply, savedUnit, rememberUnit }: {
  fields: ProbeField[]; applied?: SweepPointProbe; busy: boolean; apply: (probe?: SweepPointProbe) => void
  savedUnit?: LengthUnit; rememberUnit: (unit: LengthUnit) => void
}) {
  const [draft, edit] = useState<SweepPointProbe>(() => applied ?? {
    field: fields[0].field, quantity: fields[0].options[0], xyz_m: [0, 0, 0],
  })
  const selected = fields.find(field => field.field === draft.field)
  const quantity = selected?.options.includes(draft.quantity) ? draft.quantity : selected?.options[0]
  const valid = draft.xyz_m.every(value => Number.isFinite(value) && Math.abs(value) <= 1e9)
  const { unit, control } = useCoordinateUnit(valid, savedUnit, rememberUnit)
  return <details open={applied ? true : undefined}>
    <summary>Compare at a point</summary>
    <fieldset className="engineering-form" disabled={busy}>
      <p>Evaluate the same physical point in each saved case. Vector and complex components are interpolated before computing norm, amplitude or RMS.</p>
      <EngineeringField label="Probe field" stacked>
        <select value={selected?.field ?? ''} onChange={event => {
          const field = fields.find(item => item.field === event.target.value)!
          const xyz_m: SweepPointProbe['xyz_m'] = [...draft.xyz_m]
          if (field.dimension === 2) xyz_m[2] = 0
          edit({ field: field.field, quantity: field.options[0], xyz_m })
        }}>
          {!selected && <option value="">Select an available field</option>}
          {fields.map(item => <option key={item.field} value={item.field}>
            {fieldLabel(item.field)} ({displayUnit(item.unit)})
          </option>)}
        </select>
      </EngineeringField>
      {selected && <EngineeringField label="Probe quantity" stacked>
        <select value={quantity} onChange={event => edit({...draft, quantity: event.target.value as SweepPointProbe['quantity']})}>
          {selected.options.map(option => <option key={option} value={option}>{labels[option]}</option>)}
        </select>
      </EngineeringField>}
      {control}
      <Position name="Probe coordinates" point={draft.xyz_m} unit={unit} planar={selected?.dimension === 2}
        change={xyz_m => edit({...draft, xyz_m})} />
      <div className="engineering-actions">
        <button type="button" disabled={!valid || !quantity} onClick={() => quantity && apply({...draft, quantity})}>Evaluate point</button>
        {applied && <button type="button" onClick={() => apply()}>Clear point</button>}
      </div>
    </fieldset>
  </details>
}
