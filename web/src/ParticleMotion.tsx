import type { ParticleInertia, StokesSphere } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'

function motionVector(data: FormData, key: string): [number, number, number] {
  return [Number(data.get(key+'X')), Number(data.get(key+'Y')), Number(data.get(key+'Z'))]
}

function motionSettings(data: FormData) {
  return {
    initial_slip_m_s: motionVector(data, 'slip'),
    wall_restitution: data.get('wallImpact') === 'rebound' ? Number(data.get('restitution')) : undefined,
  }
}

export function readMotion(data: FormData): ParticleInertia {
  const acceleration = motionVector(data, 'acceleration')
  return {
    ...motionSettings(data), relaxation_s: Number(data.get('tau')),
    acceleration_m_s2: acceleration.some(v => v !== 0) ? acceleration : undefined,
  }
}

export function readStokesSphere(data: FormData, dragModel?: StokesSphere['drag_model']): StokesSphere {
  return {
    ...motionSettings(data),
    diameter_m: Number(data.get('diameter'))*1e-6,
    density_kg_m3: Number(data.get('particleDensity')),
    gravity_m_s2: motionVector(data, 'gravity'),
    ...(dragModel ? {drag_model: dragModel} : {}),
  }
}

export function ParticleMotion({ original, sphere, draft, edit }: {
  original?: ParticleInertia | null
  sphere?: { input?: StokesSphere; nonlinear: boolean }
  draft: Record<string,string>
  edit: (key: string, value: string) => void
}) {
  const input = sphere ? sphere.input : original
  const wallImpact = draft.wallImpact ?? (input?.wall_restitution != null ? 'rebound' : 'stop')
  return <>
    {sphere ? <>
      <small>{sphere.nonlinear ? 'Drag varies with the local slip Reynolds number.' : 'Stokes drag applies at low slip Reynolds number.'}
        {' '}Drag and buoyancy use the saved fluid density and molecular viscosity.</small>
      <EngineeringField label="Particle diameter (µm)">
        <input type="number" name="diameter" required min={Number.MIN_VALUE} step="any"
          value={draft.diameter ?? (sphere.input ? sphere.input.diameter_m*1e6 : '')}
          onChange={e => edit('diameter', e.target.value)} />
      </EngineeringField>
      <EngineeringField label="Particle density (kg/m³)">
        <input type="number" name="particleDensity" required min={Number.MIN_VALUE} step="any"
          value={draft.particleDensity ?? sphere.input?.density_kg_m3 ?? ''}
          onChange={e => edit('particleDensity', e.target.value)} />
      </EngineeringField>
      <details open>
        <summary>Gravity (m/s²)</summary>
        {['X','Y','Z'].map((axis,i) => (
          <EngineeringField key={axis} label={'Gravity ' + axis + ' (m/s²)'}>
            <input type="number" name={'gravity' + axis} required step="any"
              value={draft['gravity'+axis] ?? sphere.input?.gravity_m_s2[i] ?? (axis === 'Z' ? -9.80665 : 0)}
              onChange={e => edit('gravity'+axis, e.target.value)} />
          </EngineeringField>
        ))}
      </details>
    </> : <EngineeringField label="Relaxation time τ (s)" hint="One-way linear drag">
      <input type="number" name="tau" required min={2e-9} max={1e6} step="any"
        value={draft.tau ?? original?.relaxation_s ?? ''}
        onChange={e => edit('tau', e.target.value)} />
    </EngineeringField>}
    <small>Initial slip v − u is added to the local fluid velocity at each release.</small>
    {['X','Y','Z'].map((axis,i) => (
      <EngineeringField key={axis} label={'Initial slip ' + axis + ' (m/s)'}>
        <input type="number" name={'slip' + axis} required step="any"
          value={draft['slip'+axis] ?? input?.initial_slip_m_s[i] ?? 0}
          onChange={e => edit('slip'+axis,e.target.value)} />
      </EngineeringField>
    ))}
    <EngineeringField label="Wall interaction">
      <select name="wallImpact" value={wallImpact} onChange={e => edit('wallImpact', e.target.value)}>
        <option value="stop">Stop at first wall impact</option>
        <option value="rebound">Specular rebound</option>
      </select>
    </EngineeringField>
    {wallImpact === 'rebound' && <EngineeringField label="Normal restitution" hint="The tangential velocity is retained. Use this model for impacts on flat stationary wall facets.">
      <input type="number" name="restitution" required min={Number.MIN_VALUE} max={1} step="any"
        value={draft.restitution ?? input?.wall_restitution ?? 1} onChange={e => edit('restitution', e.target.value)} />
    </EngineeringField>}
    {!sphere && <details open={original?.acceleration_m_s2?.some(Boolean) || undefined}>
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
    </details>}
  </>
}
