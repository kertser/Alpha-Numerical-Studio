import { useRef, useState } from 'react'
import type { RayTable } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'

export function RayTableEditor({
  rays,
  change,
  locked,
}: {
  rays: RayTable
  change: (next: RayTable) => void
  locked: boolean
}) {
  const [error, fail] = useState('')
  const [prior, remember] = useState<string>()
  const [reading, wait] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const latest = useRef(0)
  const current = useRef(rays)
  current.current = rays
  function write(text: string) {
    latest.current++
    if (fileInput.current) {
      fileInput.current.value = ''
      fileInput.current.setCustomValidity('')
    }
    fail('')
    wait(false)
    change({ ...current.current, text })
  }
  async function read(control: HTMLInputElement) {
    const file = control.files?.[0]
    if (!file) return
    const id = ++latest.current
    const valid = () => control.isConnected && id === latest.current
    fail('')
    wait(true)
    control.setCustomValidity('Wait for the ray table to finish loading.')
    try {
      if (file.size > 131072)
        return fail('Use a ray table no larger than 128 KiB. The editor is unchanged.')
      const text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
      if (!valid()) return
      if (!text.trim() || text.includes('\0'))
        return fail('Choose a nonempty text table. The editor is unchanged.')
      if (current.current.text !== text) remember(current.current.text)
      change({ ...current.current, text })
    } catch {
      if (valid()) fail('Choose a readable UTF-8 ray table. The editor is unchanged.')
    } finally {
      if (valid()) {
        control.value = ''
        control.setCustomValidity('')
        wait(false)
      }
    }
  }
  return (
    <fieldset className="engineering-form" disabled={locked}>
      <legend>Measured rays</legend>
      <p>
        Supply x, y, z, dx, dy, dz, power (W) and optional wavelength (nm). Ray powers replace the relative
        study weights. Use a wavelength column for multiple lines.
      </p>
      <EngineeringField label="Ray coordinates">
        <select
          value={rays.length_unit}
          onChange={(e) => change({ ...rays, length_unit: e.target.value as RayTable['length_unit'] })}
        >
          {['m', 'mm', 'cm', 'um'].map((unit) => (
            <option key={unit}>{unit}</option>
          ))}
        </select>
      </EngineeringField>
      <EngineeringField label="Exterior medium" stacked>
        <select
          value={rays.exterior}
          onChange={(e) => change({ ...rays, exterior: e.target.value as RayTable['exterior'] })}
        >
          <option value="void">Void · interior origins only</option>
          <option value="ambient">Ambient · external rays, index 1</option>
        </select>
      </EngineeringField>
      <EngineeringField label="Import rays (CSV or text, 128 KiB)" stacked>
        <input
          type="file"
          ref={fileInput}
          accept=".csv,.txt,.ray,.dat"
          onChange={(e) => void read(e.currentTarget)}
        />
      </EngineeringField>
      {error && <p role="alert">{error}</p>}
      {reading && <p role="status">Reading ray table…</p>}
      <EngineeringField label="Ray table" stacked>
        <textarea
          rows={5}
          required
          maxLength={131072}
          value={rays.text}
          spellCheck={false}
          onChange={(e) => write(e.target.value)}
        />
      </EngineeringField>
      {prior !== undefined && (
        <button
          type="button"
          onClick={() => {
            write(prior)
            remember(undefined)
          }}
        >
          Restore table before import
        </button>
      )}
    </fieldset>
  )
}
