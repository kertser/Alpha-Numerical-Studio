import type { ParticleInertia } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'

export function readMotion(data: FormData): ParticleInertia {
  const vector = (key: string): [number,number,number] =>
    [Number(data.get(key+'X')), Number(data.get(key+'Y')), Number(data.get(key+'Z'))]
  const acceleration = vector('acceleration')
  return {
    relaxation_s: Number(data.get('tau')), initial_slip_m_s: vector('slip'),
    acceleration_m_s2: acceleration.some(v => v !== 0) ? acceleration : undefined,
  }
}

export function ParticleMotion({ original, draft, edit }: {
  original?: ParticleInertia | null
  draft: Record<string,string>
  edit: (key: string, value: string) => void
}) {
  return <>
    <small>One-way linear drag at low relative Reynolds number. Tracking stops at first wall contact.
      No collisions between particles.</small>
    <EngineeringField label="Relaxation time τ (s)">
      <input type="number" name="tau" required min={2e-9} max={1e6} step="any"
        value={draft.tau ?? original?.relaxation_s ?? ''}
        onChange={e => edit('tau', e.target.value)} />
    </EngineeringField>
    <small>Initial slip v − u is added to the local fluid velocity at each release.</small>
    {['X','Y','Z'].map((axis,i) => (
      <EngineeringField key={axis} label={'Initial slip ' + axis + ' (m/s)'}>
        <input type="number" name={'slip' + axis} required step="any"
          value={draft['slip'+axis] ?? original?.initial_slip_m_s[i] ?? 0}
          onChange={e => edit('slip'+axis,e.target.value)} />
      </EngineeringField>
    ))}
    <details open={original?.acceleration_m_s2?.some(Boolean) || undefined}>
      <summary>Constant acceleration (m/s²)</summary>
      <small>dv/dt = (u − v)/τ + a. Enter the net acceleration after buoyancy if applicable.
        Fluid gravity is not added automatically.</small>
      {['X','Y','Z'].map((axis,i) => (
        <EngineeringField key={axis} label={'Acceleration ' + axis + ' (m/s²)'}>
          <input type="number" name={'acceleration' + axis} required step="any"
            value={draft['acceleration'+axis] ?? original?.acceleration_m_s2?.[i] ?? 0}
            onChange={e => edit('acceleration'+axis,e.target.value)} />
        </EngineeringField>
      ))}
    </details>
  </>
}
