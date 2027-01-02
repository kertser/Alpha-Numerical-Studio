import { useState } from 'react'
import type { ProfileAnalysis } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'

type Point = ProfileAnalysis['start_m']
const powers = { m: 0, mm: 3, µm: 6 }
export type LengthUnit = keyof typeof powers

// Shift a decimal exponent instead of rounding a dimensional input twice.
// The displayed unit never rewrites stored points or expression units.
export function lengthValue(value: number, unit: LengthUnit, toSI = false) {
  if (!Number.isFinite(value) || unit === 'm') return value
  const [coefficient, exponent = '0'] = String(value).split('e')
  return Number(coefficient + 'e' + (Number(exponent) + (toSI ? -1 : 1) * powers[unit]))
}

export function useCoordinateUnit(valid: boolean, saved?: LengthUnit, remember?: (unit: LengthUnit) => void) {
  const [local, setUnit] = useState<LengthUnit>('m')
  const unit = saved && Object.hasOwn(powers, saved) ? saved : local
  const control = <EngineeringField label="Coordinate unit">
    <select value={unit} disabled={!valid} onChange={event => {
      const next = event.target.value as LengthUnit
      setUnit(next)
      remember?.(next)
    }}>
      {Object.keys(powers).map(key => <option key={key}>{key}</option>)}
    </select>
  </EngineeringField>
  return { unit, control }
}

export function Position({ name, point, unit, change, prefix, planar }: {
  name: string; point: Point; unit: LengthUnit; change: (next: Point) => void; prefix?: string; planar?: boolean
}) {
  return <fieldset key={unit} className="profile-coordinates">
    <legend>{name} ({unit})</legend>
    {['X', 'Y', 'Z'].slice(0, planar ? 2 : 3).map((axis, index) => (
      <label key={axis}>
        {axis}
        <input type="number" step="any" required inputMode="decimal"
          defaultValue={Number.isFinite(point[index]) ? lengthValue(point[index], unit) : ''}
          name={prefix ? prefix + axis.toLowerCase() : name + '-' + axis}
          onChange={event => {
            const next: Point = [...point]
            next[index] = lengthValue(event.target.valueAsNumber, unit, true)
            change(next)
          }} />
      </label>
    ))}
  </fieldset>
}
