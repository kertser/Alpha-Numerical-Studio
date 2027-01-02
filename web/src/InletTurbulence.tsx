import type { InletTurbulence, FoamTurbulence } from '../../experiments/p2/contracts'
import { EngineeringField } from './EngineeringForm'

type Method = InletTurbulence['method'] | 'inherit'
type LengthSource = NonNullable<InletTurbulence['length_source']>
export type InletDraft = {
  method: Method
  lengthSource: LengthSource
  intensity: string
  viscosityRatio: string
  length: string
  speed: string
  k: string
  dissipation: string
}

export function inletDraft(saved?: InletTurbulence | null): InletDraft {
  return {
    method: saved?.method ?? 'inherit',
    lengthSource: saved?.length_source ?? (saved?.length_m != null ? 'manual' : 'inherit'),
    intensity: saved?.intensity == null ? '' : String(100 * saved.intensity),
    viscosityRatio: saved?.viscosity_ratio == null ? '' : String(saved.viscosity_ratio),
    length: saved?.length_m == null ? '' : String(saved.length_m),
    speed: saved?.speed_m_s == null ? '' : String(saved.speed_m_s),
    k: saved?.k == null ? '' : String(saved.k),
    dissipation: saved?.dissipation == null ? '' : String(saved.dissipation),
  }
}

export function inletInput(draft: InletDraft, pressure: boolean): InletTurbulence | null {
  const { method } = draft
  if (method === 'inherit') return null
  function positive(text: string, name: string, max: number) {
    const value = Number(text)
    if (!Number.isFinite(value) || value <= 0 || value > max)
      throw new Error(`${name} must be greater than zero and at most ${max}.`)
    return value
  }
  if (method === 'modified_viscosity_ratio')
    return { method, viscosity_ratio: positive(draft.viscosityRatio, 'Modified viscosity ratio', 1000) }
  if (method === 'intensity')
    return {
      method,
      length_source: draft.lengthSource,
      intensity: draft.intensity.trim() ? positive(draft.intensity, 'Intensity (%)', 100) / 100 : null,
      length_m:
        draft.lengthSource === 'manual' ? positive(draft.length, 'Turbulence length (m)', 1e6) : null,
      speed_m_s:
        pressure && draft.speed.trim() ? positive(draft.speed, 'Reference speed (m/s)', 1e6) : null,
    }
  if (method === 'viscosity_ratio')
    return {
      method,
      intensity: draft.intensity.trim() ? positive(draft.intensity, 'Intensity (%)', 100) / 100 : null,
      viscosity_ratio: positive(draft.viscosityRatio, 'Turbulent viscosity ratio', 1e6),
      speed_m_s: pressure ? positive(draft.speed, 'Reference speed (m/s)', 1e6) : null,
    }
  return {
    method,
    k: positive(draft.k, 'Turbulent kinetic energy', 1e12),
    dissipation: positive(
      draft.dissipation,
      method === 'k_epsilon' ? 'Dissipation rate' : 'Specific dissipation',
      1e18,
    ),
  }
}

export function InletTurbulenceEditor({
  draft,
  defaults,
  pressure,
  onChange,
}: {
  draft: InletDraft
  defaults: FoamTurbulence
  pressure: boolean
  onChange: (value: InletDraft) => void
}) {
  const alpha = Number((100 * (defaults.intensity ?? .05)).toPrecision(5)) + '%'
  const modified = defaults.closure === 'spalart_allmaras'
  const mismatch = draft.method !== 'inherit' && modified !== (draft.method === 'modified_viscosity_ratio')
  const needsSpeed = draft.method === 'intensity' || draft.method === 'viscosity_ratio'
  return (
    <details className="engineering-form" open={draft.method !== 'inherit' || undefined}>
      <summary>Inlet turbulence</summary>
      <EngineeringField label="Specification">
        <select
          id="input-inlet-turbulence-specification"
          aria-label="Turbulence specification"
          value={draft.method}
          onChange={(event) => onChange({ ...draft, method: event.target.value as Method })}
        >
          <option value="inherit">Inherit physics defaults</option>
          {mismatch && <option value={draft.method} disabled>Update specification for this closure</option>}
          {modified ? <option value="modified_viscosity_ratio">Modified viscosity ratio (ν̃/ν)</option> : <>
            <option value="intensity">Intensity and length</option>
            <option value="viscosity_ratio">Intensity and viscosity ratio</option>
            <option value="k_epsilon">Prescribed k and ε</option>
            <option value="k_omega">Prescribed k and ω</option>
          </>}
        </select>
      </EngineeringField>
      {modified && draft.method === 'inherit' && <p>Inherited ν̃/ν = {defaults.modified_viscosity_ratio ?? 3}.</p>}
      {modified && draft.method === 'modified_viscosity_ratio' && (
        <EngineeringField label="Modified viscosity ratio (ν̃/ν)">
          <input inputMode="decimal" required value={draft.viscosityRatio}
            onChange={(event) => onChange({ ...draft, viscosityRatio: event.target.value })} />
        </EngineeringField>
      )}
      {!modified && draft.method === 'inherit' && (
        <p>
          {alpha} intensity ·{' '}
          {defaults.length_m != null
            ? `${defaults.length_m} m`
            : defaults.length_rule === 'hydraulic'
              ? '0.07 × hydraulic diameter for internal flow'
              : 'Original project length estimate'}
        </p>
      )}
      {!modified && draft.method === 'inherit' && pressure && defaults.length_rule === 'hydraulic' && (
        <p>Specify a reference speed or direct turbulence quantities for this pressure inlet.</p>
      )}
      {!mismatch && needsSpeed && (
        <>
          <EngineeringField label="Intensity (%)" hint={`Inherited nominal intensity ${alpha}.`}>
            <input
              aria-label="Inlet intensity (%)"
              inputMode="decimal"
              value={draft.intensity}
              onChange={(event) => onChange({ ...draft, intensity: event.target.value })}
            />
          </EngineeringField>
          {draft.method === 'intensity' && (
            <EngineeringField
              label="Length source"
              hint="Use a specified length or a different specification for external flow."
            >
              <select
                value={draft.lengthSource}
                onChange={(event) => onChange({ ...draft, lengthSource: event.target.value as LengthSource })}
              >
                <option value="inherit">Inherit physics length rule</option>
                <option value="hydraulic">Internal flow · 0.07 × Dₕ</option>
                <option value="manual">Specified length</option>
              </select>
            </EngineeringField>
          )}
          {draft.method === 'intensity' && draft.lengthSource === 'manual' && (
            <EngineeringField label="Length (m)">
              <input
                aria-label="Inlet turbulence length (m)"
                inputMode="decimal"
                value={draft.length}
                onChange={(event) => onChange({ ...draft, length: event.target.value })}
              />
            </EngineeringField>
          )}
          {draft.method === 'viscosity_ratio' && (
            <EngineeringField label="Viscosity ratio (νₜ/ν)" hint="Use the ratio of turbulent to molecular viscosity at the inlet.">
              <input
                inputMode="decimal"
                required
                value={draft.viscosityRatio}
                onChange={(event) => onChange({ ...draft, viscosityRatio: event.target.value })}
              />
            </EngineeringField>
          )}
          {pressure && (
            <EngineeringField
              label="Reference speed (m/s)"
              hint="Use the expected inlet speed at the operating point."
            >
              <input
                id="input-inlet-reference-speed"
                inputMode="decimal"
                required={draft.method === 'viscosity_ratio'}
                value={draft.speed}
                onChange={(event) => onChange({ ...draft, speed: event.target.value })}
              />
            </EngineeringField>
          )}
        </>
      )}
      {!mismatch && (draft.method === 'k_epsilon' || draft.method === 'k_omega') && (
        <>
          <EngineeringField label="k (m²/s²)">
            <input
              aria-label="Turbulent kinetic energy"
              inputMode="decimal"
              value={draft.k}
              onChange={(event) => onChange({ ...draft, k: event.target.value })}
            />
          </EngineeringField>
          <EngineeringField label={draft.method === 'k_epsilon' ? 'ε (m²/s³)' : 'ω (1/s)'}>
            <input
              aria-label="Turbulent dissipation"
              inputMode="decimal"
              value={draft.dissipation}
              onChange={(event) => onChange({ ...draft, dissipation: event.target.value })}
            />
          </EngineeringField>
          <p>For the other dissipation variable, the solver initialization uses ε = 0.09 k ω.</p>
        </>
      )}
    </details>
  )
}
