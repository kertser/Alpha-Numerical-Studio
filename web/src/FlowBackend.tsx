import { EngineeringField } from './EngineeringForm'
import { useState } from 'react'
import type { ConfigureFlow, FlowBackend } from '../../experiments/p2/contracts'

export type FoamSettings = Pick<
  FlowBackend,
  'version' | 'processes' | 'cell_size_m' | 'distribution' | 'turbulence' | 'numerics' | 'free_surface'
>
type FoamVersion = NonNullable<FlowBackend['version']>
export type Closure = NonNullable<FlowBackend['turbulence']>['closure']
export type FlowDraft = Record<string, string>
const rectangularFillFields = [
  ['liquid_width', 'Initial liquid width (m)'],
  ['liquid_height', 'Initial liquid height (m)'],
] as const
const dropCenterFields = [
  ['dropCenterX', 'Drop centre X (m)'],
  ['dropCenterY', 'Drop centre Y (m)'],
  ['dropCenterZ', 'Drop centre Z (m)'],
] as const
const tankFields = [
  ['gas_density', 'Gas density (kg/m³)', 1.2],
  ['gas_viscosity', 'Gas dynamic viscosity (Pa·s)', 1.8e-5],
  ['surface_tension', 'Surface tension (N/m)', .072],
  ['gravity', 'Downward gravity (m/s²)', 9.81],
] as const

export const foamClosureLabels = {
  k_epsilon: 'RANS k–ε',
  k_omega_sst: 'RANS k–ω SST',
  rng_k_epsilon: 'RANS RNG k–ε',
  realizable_k_epsilon: 'RANS realizable k–ε',
  spalart_allmaras: 'RANS Spalart–Allmaras',
} satisfies Record<Closure, string>

const originalClosures: Closure[] = ['k_epsilon', 'k_omega_sst']
const foundation14Closures: Closure[] = [...originalClosures, 'rng_k_epsilon', 'realizable_k_epsilon', 'spalart_allmaras']

export function flowDetails(formulation: ConfigureFlow['formulation'], closure: Closure, planar: boolean, axial = false) {
  if (axial) return {
    description: (formulation === 'stokes' ? 'Creeping flow without inertia.' : 'Laminar Navier–Stokes flow.') +
      ' No swirl. X is radius and Y is axial. Assign Symmetry on edges at X = 0.',
    backend: 'Elmer',
    studies: 'Stationary, time dependent · axisymmetric',
  }
  switch (formulation) {
    case 'stokes':
      return {
        description: 'Incompressible creeping flow with inertia omitted.',
        studies: 'Stationary',
        backend: 'Elmer',
      }
    case 'k_epsilon':
      return {
        description: 'Incompressible RANS with Elmer k–ε and Reichardt wall functions.',
        studies: 'Stationary · planar',
        backend: 'Elmer',
      }
    case 'rans':
      return {
        description: closure === 'spalart_allmaras'
          ? 'One-equation RANS with wall-resolved modified viscosity. Set ν̃/ν at the inlet and resolve the viscous sublayer.'
          : 'Incompressible turbulent flow using ' + foamClosureLabels[closure] + '. Configure turbulence at each inlet.',
        studies: 'Stationary, time dependent',
        backend:
          !planar || !originalClosures.includes(closure)
            ? 'OpenFOAM Foundation 14'
            : 'OpenFOAM Foundation 13 or 14',
      }
    default:
      return {
        description: 'Incompressible laminar Navier–Stokes flow.',
        studies: 'Stationary, time dependent',
        backend: planar ? 'Elmer (stationary) or OpenFOAM 13/14' : 'Elmer or OpenFOAM Foundation 13/14',
      }
  }
}

export function FlowFormulation({
  value,
  turbulence,
  versions,
  version,
  planar,
  axial = false,
  coupled = false,
  planarTransient,
  locked,
  commit,
  formId,
  onSelection,
}: {
  value: ConfigureFlow['formulation']
  turbulence?: FoamSettings['turbulence']
  versions: FoamVersion[]
  version?: FoamVersion
  planar: boolean
  axial?: boolean
  coupled?: boolean
  planarTransient: boolean
  locked: boolean
  commit: (change: ConfigureFlow) => unknown
  formId?: string
  onSelection?: (formulation: ConfigureFlow['formulation'], closure: Closure) => void
}) {
  const [formulation, choose] = useState(value)
  const [closure, selectClosure] = useState<Closure>(turbulence?.closure ?? 'k_epsilon')
  const canUse14 = version ? version === '14' : versions.includes('14')
  const needs14ForRans = !planar && version === '13'
  const closures = canUse14 ? foundation14Closures : originalClosures
  const ransAvailable = !needs14ForRans && closures.includes(closure)
  const details = flowDetails(formulation, closure, planar, axial)
  return (
    <form
      id={formId}
      className="engineering-form"
      onSubmit={(event) => {
        event.preventDefault()
        if (locked || (formulation === 'rans' && !ransAvailable)) return
        const data = new FormData(event.currentTarget)
        const inletDefaults: FoamSettings['turbulence'] = closure === 'spalart_allmaras'
          ? { closure, modified_viscosity_ratio: formId ? 3 : Number(data.get('saRatio')) }
          : {
              closure,
              intensity: formId ? .05 : Number(data.get('intensity')) / 100,
              length_m: !formId && data.get('length') ? Number(data.get('length')) : null,
              length_rule: data.get('rule') === 'legacy' ? 'legacy' : 'hydraulic',
            }
        void commit({
          op: 'configure-flow',
          formulation,
          turbulence: formulation === 'rans' ? inletDefaults : null,
        })
      }}
    >
      <fieldset disabled={locked}>
        <EngineeringField label="Flow formulation" hint={needs14ForRans
          ? 'For 3D RANS, select Foundation 14 in Study → Configure solver.'
          : undefined}>
          <select
            aria-label="Flow formulation"
            value={formulation}
            onChange={(event) => {
              const next = event.target.value as ConfigureFlow['formulation']
              choose(next)
              onSelection?.(next, closure)
            }}
          >
            <option value="laminar">Laminar · Navier–Stokes</option>
            <option value="stokes" disabled={planarTransient}>
              Creeping · Stokes
            </option>
            {planar && !axial && !coupled && (
              <option value="k_epsilon" disabled={planarTransient}>
                Turbulent · Elmer k–ε
              </option>
            )}
            {!axial && !coupled && <option value="rans" disabled={needs14ForRans}>Turbulent · OpenFOAM RANS</option>}
          </select>
        </EngineeringField>
        {formulation === 'rans' && (
          <EngineeringField
            label="Turbulence model"
            hint={!canUse14 ? 'RNG k–ε, realizable k–ε and Spalart–Allmaras require Foundation 14.' : undefined}
          >
            <select
              aria-label="Turbulence model"
              value={closure}
              onChange={(event) => {
                const next = event.target.value as Closure
                selectClosure(next)
                onSelection?.(formulation, next)
              }}
            >
              {!closures.includes(closure) && (
                <option value={closure} disabled>
                  {foamClosureLabels[closure]}
                </option>
              )}
              {closures.map((key) => (
                <option key={key} value={key}>
                  {foamClosureLabels[key]}
                </option>
              ))}
            </select>
          </EngineeringField>
        )}
        {!formId && (
          <>
            <p>{details.description}</p>
            {formulation === 'rans' && closure === 'spalart_allmaras' && (
              <EngineeringField label="Inherited modified viscosity ratio (ν̃/ν)">
                <input name="saRatio" type="number" min="1e-10" max="1000" step="any" required
                  defaultValue={turbulence?.modified_viscosity_ratio ?? 3} />
              </EngineeringField>
            )}
            {formulation === 'rans' && closure !== 'spalart_allmaras' && (
              <details className="engineering-form">
                <summary>Inherited inlet defaults</summary>
                <EngineeringField label="Intensity (%)">
                  <input
                    name="intensity"
                    type="number"
                    min="1e-10"
                    max="100"
                    step="any"
                    required
                    defaultValue={100 * (turbulence?.intensity ?? 0.05)}
                  />
                </EngineeringField>
                <EngineeringField
                  label="Length (m)"
                  hint="Leave blank to resolve the length from each inlet geometry."
                >
                  <input
                    name="length"
                    type="number"
                    min="1e-12"
                    max="1e6"
                    step="any"
                    defaultValue={turbulence?.length_m ?? ''}
                  />
                </EngineeringField>
                {!!turbulence && (
                  <EngineeringField label="Automatic length">
                    <select name="rule" defaultValue={turbulence.length_rule ?? 'legacy'}>
                      <option value="hydraulic">0.07 × hydraulic diameter</option>
                      <option value="legacy">Preserve original project estimate</option>
                    </select>
                  </EngineeringField>
                )}
              </details>
            )}
            <button type="submit" disabled={formulation === 'rans' && !ransAvailable}>
              Apply formulation
            </button>
          </>
        )}
      </fieldset>
    </form>
  )
}

export function FlowSettings({
  settings,
  versions,
  defaultVersion,
  transient,
  spatial,
  study,
  locked,
  draft,
  edit,
  conflict,
  commit,
}: {
  settings?: FoamSettings
  versions: FoamVersion[]
  defaultVersion?: FoamVersion
  transient: boolean
  spatial: boolean
  study: string
  locked: boolean
  draft?: FlowDraft
  edit: (next?: FlowDraft) => void
  conflict: boolean
  commit: (change: FlowBackend) => unknown
}) {
  const grid = settings?.distribution
  const turbulence = settings?.turbulence
  const numerics = settings?.numerics
  const tank = settings?.free_surface
  const tankAvailable = transient && !turbulence && (versions.includes('14') || !!tank)
  const freeSurface = tankAvailable && (draft?.freeSurface === undefined ? !!tank : draft.freeSurface === 'true')
  const spherical = spatial && (draft?.fillShape === undefined ? !!tank?.initial_drop : draft.fillShape === 'drop')
  const initial = (key: string, value: string | number) => draft?.[key] ?? value
  const fixed = draft?.fixed === undefined ? !!grid : draft.fixed === 'true'
  const version = (freeSurface ? '14' : initial('version', settings?.version ?? defaultVersion ?? '')) as FoamVersion | ''
  const needs14 = !!turbulence && (spatial || !originalClosures.includes(turbulence.closure))
  const modelAvailable = !needs14 || version === '14'
  const [issue, fail] = useState('')
  return (
    <form
      className="engineering-form"
      onChange={(event) => {
        const input = event.target
        if (input instanceof HTMLInputElement && input.name && input.name !== 'fixed')
          edit({ ...draft, [input.name]: input.value })
      }}
      onSubmit={(e) => {
        e.preventDefault()
        if (locked || conflict) return
        const data = new FormData(e.currentTarget)
        const read = (key: string) => Number(data.get(key))
        const optional = (key: string) => (data.get(key) ? read(key) : null)
        if (!modelAvailable) return fail('Select a flow model available in this Foundation version.')
        const free_surface: FlowBackend['free_surface'] = freeSurface ? {
          ...(spherical ? { initial_drop: { center_m: [read('dropCenterX'), read('dropCenterY'), read('dropCenterZ')], radius_m: read('dropRadius') } }
            : { liquid_width: read('liquid_width'), liquid_height: read('liquid_height') }),
          gas_density: read('gas_density'), gas_viscosity: read('gas_viscosity'),
          surface_tension: read('surface_tension'), gravity: read('gravity'),
        } : null
        const distribution: FlowBackend['distribution'] = fixed ? {
          nx: read('nx'), ny: read('ny'), expansion_y: read('ratio'),
          ...(spatial ? { nz: read('nz'), expansion_z: read('ratioZ') } : {}),
        } : null
        if (distribution) {
          if (distribution.nx * distribution.ny * (distribution.nz ?? 1) > 100000)
            return fail('Reduce the mesh to at most 100,000 cells.')
          if (distribution.expansion_y !== 1 && (distribution.ny < 4 || distribution.ny % 2))
            return fail('Symmetric grading requires an even Y count of at least four.')
          if (distribution.nz && distribution.expansion_z !== 1 && (distribution.nz < 4 || distribution.nz % 2))
            return fail('Symmetric grading requires an even Z count of at least four.')
        }
        fail('')
        void commit({
          op: 'flow-backend',
          study,
          backend: 'openfoam',
          version: version || undefined,
          processes: read('processes'),
          free_surface,
          distribution,
          cell_size_m: fixed || !data.get('spacing') ? null : read('spacing'),
          numerics: {
            linear_tolerance: read('linearTolerance'),
            linear_iterations: read('linearIterations'),
            nonorthogonal: freeSurface ? 0 : read('nonorthogonal'),
            ...(transient
              ? {
                  outer_correctors: freeSurface ? 1 : read('outerCorrectors'),
                  pressure_correctors: read('pressureCorrectors'),
                }
              : {
                  iterations: read('iterations'),
                  residual_tolerance: read('residualTolerance'),
                  relaxation: optional('relaxation'),
                }),
          },
        })
      }}
    >
      {conflict && (
        <p role="alert">
          Saved solver settings changed while this draft was open. Discard the draft to load the saved
          settings.
        </p>
      )}
      <fieldset disabled={locked || conflict}>
        <legend>Finite volume · OpenFOAM Foundation</legend>
        <p>
          {transient ? 'Time-dependent' : 'Stationary'}{' '}
          {(freeSurface || fixed) && spatial ? '3D flow with a rectangular block mesh.' : spatial
            ? '3D flow with a Gmsh spatial mesh checked by OpenFOAM.'
            : 'planar flow with a block mesh.'}
        </p>
        {tankAvailable && <EngineeringField label="Flow model">
          <select value={freeSurface ? 'tank' : 'single'} onChange={e => edit({ ...draft, freeSurface: String(e.target.value === 'tank') })}>
            <option value="single">Single-phase flow</option>
            <option value="tank">Tank · free surface</option>
          </select>
        </EngineeringField>}
        {freeSurface && <>
          <small>Foundation 14. The material assignment supplies the liquid. Use no-slip walls.
            {' '}To vent the tank, add an Outlet with Pressure to the top {spatial ? 'face' : 'edge'}.</small>
          {spatial && <EngineeringField label="Initial liquid region">
            <select value={spherical ? 'drop' : 'rectangle'}
              onChange={event => edit({ ...draft, fillShape: event.target.value })}>
              <option value="rectangle">Rectangular fill</option>
              <option value="drop">Spherical drop</option>
            </select>
          </EngineeringField>}
          {spherical ? <>
            {dropCenterFields.map(([key, label], index) => <EngineeringField key={key} label={label}>
              <input name={key} type="number" step="any" required
                defaultValue={initial(key, tank?.initial_drop?.center_m[index] ?? '')} />
            </EngineeringField>)}
            <EngineeringField label="Drop radius (m)">
              <input name="dropRadius" type="number" step="any" required min={1e-12}
                defaultValue={initial('dropRadius', tank?.initial_drop?.radius_m ?? '')} />
            </EngineeringField>
          </> : <>
            <small>The initial fill starts at the lower-left corner.{spatial && ' It spans the tank depth in Z.'}</small>
            {rectangularFillFields.map(([key, label]) => <EngineeringField key={key} label={label}>
              <input name={key} required type="number" step="any" min={1e-12}
                defaultValue={initial(key, tank?.[key] ?? '')} />
            </EngineeringField>)}
          </>}
          {tankFields.map(([key, label, fallback]) => <EngineeringField key={key} label={label}>
            <input name={key} required type="number" step="any" min={key === 'gravity' || key === 'surface_tension' ? 0 : 1e-12}
              defaultValue={initial(key, tank?.[key] ?? fallback)} />
          </EngineeringField>)}
        </>}
        <EngineeringField label="Foundation version"
          hint={needs14 ? 'This turbulence model requires Foundation 14 for the current dimension.' : undefined}>
          <select
            name="version"
            required
            value={version}
            disabled={freeSurface}
            onChange={(e) => edit({ ...draft, version: e.target.value })}
          >
            {!settings?.version && !defaultVersion && <option value="">Choose a version</option>}
            {settings?.version && !versions.includes(settings.version) && (
              <option value={settings.version}>{settings.version} · unavailable on this workstation</option>
            )}
            {versions.map((version) => (
              <option key={version} value={version} disabled={needs14 && version !== '14'}>
                {version}
                {version === defaultVersion ? ' · default for new studies' : ''}
              </option>
            ))}
          </select>
        </EngineeringField>
        <EngineeringField label="MPI processes">
          <input
            name="processes"
            type="number"
            min="1"
            max="8"
            step="1"
            required
            defaultValue={initial('processes', settings?.processes ?? 1)}
          />
        </EngineeringField>
        {!freeSurface && <p>
          {turbulence ? foamClosureLabels[turbulence.closure] : 'Laminar flow'} · Set the formulation in
          Single-Phase Flow.
        </p>}
        <label>
          <input
            type="checkbox"
            name="fixed"
            checked={fixed}
            onChange={(e) => edit({ ...draft, fixed: String(e.target.checked) })}
          />
          Specify cell counts
        </label>
        {fixed ? (
          <>
            <p>{spatial ? 'Use one axis-aligned block. Y and Z grading are symmetric.' :
              'Use one axis-aligned rectangle. Y grading is symmetric about the centreline.'}</p>
            <EngineeringField label="X cells">
              <input
                type="number"
                name="nx"
                required
                min="2"
                max="10000"
                defaultValue={initial('nx', grid?.nx ?? '')}
              />
            </EngineeringField>
            <EngineeringField label="Y cells">
              <input
                type="number"
                name="ny"
                required
                min="2"
                max="10000"
                defaultValue={initial('ny', grid?.ny ?? '')}
              />
            </EngineeringField>
            <EngineeringField label="Y expansion ratio"
              hint="Size of the centreline cell divided by the size of the wall-adjacent cell.">
              <input
                type="number"
                name="ratio"
                required
                min="1"
                max="100"
                step="any"
                defaultValue={initial('ratio', grid?.expansion_y ?? 1)}
              />
            </EngineeringField>
            {spatial && <>
              <EngineeringField label="Z cells">
                <input type="number" name="nz" required min="2" max="10000"
                  defaultValue={initial('nz', grid?.nz ?? '')} />
              </EngineeringField>
              <EngineeringField label="Z expansion ratio"
                hint="Size of the centreline cell divided by the size of the wall-adjacent cell.">
                <input type="number" name="ratioZ" required min="1" max="100" step="any"
                  defaultValue={initial('ratioZ', grid?.expansion_z ?? 1)} />
              </EngineeringField>
            </>}
          </>
        ) : (
          <EngineeringField label={spatial && !freeSurface ? 'Maximum mesh size (m)' : 'Maximum cell size (m)'}>
            <input
              name="spacing"
              defaultValue={initial('spacing', settings?.cell_size_m ?? '')}
              placeholder="Automatic"
              type="number"
              step="any"
              min="1e-12"
              max="1e6"
            />
          </EngineeringField>
        )}
        <details
          open={
            draft &&
            [
              'linearTolerance',
              'linearIterations',
              'nonorthogonal',
              'outerCorrectors',
              'pressureCorrectors',
              'residualTolerance',
              'iterations',
              'relaxation',
            ].some((key) => key in draft)
              ? true
              : undefined
          }
          onInvalid={(e) => {
            e.currentTarget.open = true
          }}
        >
          <summary>Convergence and pressure correction</summary>
          <EngineeringField label="Linear residual tolerance">
            <input
              name="linearTolerance"
              type="number"
              required
              min="1e-14"
              max=".1"
              step="any"
              defaultValue={initial('linearTolerance', numerics?.linear_tolerance ?? 1e-10)}
            />
          </EngineeringField>
          <EngineeringField label="Maximum linear iterations">
            <input
              name="linearIterations"
              type="number"
              required
              min="1"
              max="4000"
              defaultValue={initial('linearIterations', numerics?.linear_iterations ?? 1000)}
            />
          </EngineeringField>
          {!freeSurface && <EngineeringField label="Non-orthogonal corrections">
            <input
              name="nonorthogonal"
              type="number"
              required
              min="0"
              max="6"
              defaultValue={initial('nonorthogonal', numerics?.nonorthogonal ?? 0)}
            />
          </EngineeringField>}
          {transient ? (
            <>
              {!freeSurface && <EngineeringField label="PIMPLE outer corrections per time step">
                <input
                  name="outerCorrectors"
                  type="number"
                  required
                  min="1"
                  max="8"
                  defaultValue={initial('outerCorrectors', numerics?.outer_correctors ?? 1)}
                />
              </EngineeringField>}
              <EngineeringField label="Pressure corrections per outer iteration">
                <input
                  name="pressureCorrectors"
                  type="number"
                  required
                  min="1"
                  max="8"
                  defaultValue={initial('pressureCorrectors', numerics?.pressure_correctors ?? 2)}
                />
              </EngineeringField>
            </>
          ) : (
            <>
              <EngineeringField label="SIMPLE convergence tolerance">
                <input
                  name="residualTolerance"
                  type="number"
                  required
                  min="1e-14"
                  max=".1"
                  step="any"
                  defaultValue={initial('residualTolerance', numerics?.residual_tolerance ?? 1e-7)}
                />
              </EngineeringField>
              <EngineeringField label="Maximum SIMPLE iterations">
                <input
                  name="iterations"
                  type="number"
                  required
                  min="1"
                  max="6000"
                  defaultValue={initial('iterations', numerics?.iterations ?? 2000)}
                />
              </EngineeringField>
              <EngineeringField label="Equation relaxation factor">
                <input
                  name="relaxation"
                  type="number"
                  min="1e-9"
                  max="1"
                  step="any"
                  placeholder="Solver default"
                  defaultValue={initial('relaxation', numerics?.relaxation ?? '')}
                />
              </EngineeringField>
            </>
          )}
        </details>
        {issue && <p role="alert">{issue}</p>}
        <button type="submit">Save OpenFOAM configuration</button>
        {settings && !turbulence && (!transient || spatial) && (
          <button type="button" onClick={() => commit({ op: 'flow-backend', study, backend: 'elmer' })}>
            Use Elmer laminar flow
          </button>
        )}
      </fieldset>
      {draft && (
        <button type="button" disabled={locked} onClick={() => edit()}>
          Discard solver draft
        </button>
      )}
    </form>
  )
}
