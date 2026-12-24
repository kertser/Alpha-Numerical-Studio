import { createContext, useContext } from 'react'
import { defaults, presentation, notations, type Display, type UnitScale } from './numbers'

export const DisplayContext = createContext(presentation(defaults, []))
export const useDisplay = () => useContext(DisplayContext)
export function DisplayControls({
  value,
  scales,
  onChange,
}: {
  value: Display
  scales: UnitScale[]
  onChange: (next: Display) => void
}) {
  const preview = presentation(value, scales)
  return (
    <>
      <h4>Scientific display</h4>
      <div className="row wrap">
        <label>
          Significant digits{' '}
          <select
            aria-label="Significant digits"
            value={value.digits}
            onChange={(e) => onChange({ ...value, digits: Number(e.target.value) })}
          >
            {Array.from({ length: 10 }, (_, i) => (
              <option key={i}>{i + 3}</option>
            ))}
          </select>
        </label>
        <label>
          Notation{' '}
          <select
            aria-label="Notation"
            value={value.notation}
            onChange={(e) => onChange({ ...value, notation: e.target.value as Display['notation'] })}
          >
            {notations.map((n) => (
              <option key={n} value={n}>
                {n[0].toUpperCase() + n.slice(1)}
              </option>
            ))}
          </select>
        </label>
        {!!scales.length && (
          <label>
            Temperature{' '}
            <select
              aria-label="Temperature"
              value={preview.unit}
              onChange={(e) => onChange({ ...value, temperature: e.target.value })}
            >
              {scales.map(([label]) => (
                <option key={label}>{label}</option>
              ))}
            </select>
          </label>
        )}
      </div>
      <p>
        {scales.length
          ? 'Example · ' + preview.temperature(330.44978353725674) + ' ' + preview.unit + '. '
          : ''}
        Display digits do not establish physical accuracy or uncertainty. Inputs, evidence and CSV retain
        source units and precision.
      </p>
    </>
  )
}
