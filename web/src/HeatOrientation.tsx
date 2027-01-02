import type { ConductivityOrientation } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'

const angles = ['x_deg', 'y_deg', 'z_deg'] as const
type OrientationDraft = Record<typeof angles[number], string>

export function orientationDraft(orientation?: ConductivityOrientation | null): OrientationDraft {
  return { x_deg: String(orientation?.x_deg ?? 0), y_deg: String(orientation?.y_deg ?? 0), z_deg: String(orientation?.z_deg ?? 0) }
}

export function orientationInput(draft: OrientationDraft, planar: boolean): ConductivityOrientation | null {
  const x = planar ? 0 : Number(draft.x_deg)
  const y = planar ? 0 : Number(draft.y_deg)
  const z = Number(draft.z_deg)
  if (![x, y, z].every(angle => Number.isFinite(angle) && Math.abs(angle) <= 360)) {
    throw new Error('Enter material rotation angles between −360° and 360°.')
  }
  return x || y || z ? { x_deg: x, y_deg: y, z_deg: z } : null
}

export function HeatOrientation({ planar, draft, change }: {
  planar: boolean; draft: OrientationDraft; change: (draft: OrientationDraft) => void
}) {
  return <fieldset className="engineering-form">
    <legend>Material axes</legend>
    {(planar ? angles.slice(2) : angles).map((axis, index) => (
      <EngineeringField key={axis} label={`Rotation about component ${axis[0].toUpperCase()} (°)`}
        hint={index === 0 ? (planar ? 'Positive angles rotate material X towards component Y.' :
          'Right-hand rotations apply about fixed component axes in X, Y, Z order.') : undefined}>
        <input type="number" min={-360} max={360} step="any" inputMode="decimal" value={draft[axis]}
          onChange={event => change({...draft, [axis]: event.target.value})} />
      </EngineeringField>
    ))}
  </fieldset>
}
