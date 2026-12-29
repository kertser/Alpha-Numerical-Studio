import { useState } from 'react'
import type { ConfigureFlow, FlowBackend } from '../../experiments/p2/contracts'

export type FoamSettings = Pick<
  FlowBackend,
  'version' | 'processes' | 'cell_size_m' | 'distribution' | 'turbulence' | 'numerics'
>
type FoamVersion = NonNullable<FlowBackend['version']>
type Closure = NonNullable<FlowBackend['turbulence']>['closure']
export type FlowDraft = Record<string, string>

export const foamClosureLabels = {
  k_epsilon: 'RANS k–ε',
  k_omega_sst: 'RANS k–ω SST',
  rng_k_epsilon: 'RANS RNG k–ε',
  realizable_k_epsilon: 'RANS realizable k–ε',
} satisfies Record<Closure, string>

const originalClosures: Closure[] = ['k_epsilon', 'k_omega_sst']
const foundation14Closures: Closure[] = [...originalClosures, 'rng_k_epsilon', 'realizable_k_epsilon']

export function FlowFormulation({
  value,
  turbulence,
  versions,
  version,
  planar,
  planarTransient,
  locked,
  commit,
  formId,
}: {
  value: ConfigureFlow['formulation']
  turbulence?: FoamSettings['turbulence']
  versions: FoamVersion[]
  version?: FoamVersion
  planar: boolean
  planarTransient: boolean
  locked: boolean
  commit: (change: ConfigureFlow) => unknown
  formId?: string
}) {
  const [formulation, choose] = useState(value)
  const [closure, selectClosure] = useState<Closure>(turbulence?.closure ?? 'k_epsilon')
  const canUse14 = version ? version === '14' : versions.includes('14')
  const closures = canUse14 ? foundation14Closures : originalClosures
  return (
    <form
      id={formId}
      className="scienceFields"
      onSubmit={(event) => {
        event.preventDefault()
        if (locked || (formulation === 'rans' && !closures.includes(closure))) return
        const data = new FormData(event.currentTarget)
        void commit({
          op: 'configure-flow',
          formulation,
          turbulence:
            formulation === 'rans'
              ? {
                  closure,
                  intensity: Number(data.get('intensity')) / 100,
                  length_m: data.get('length') ? Number(data.get('length')) : null,
                }
              : null,
        })
      }}
    >
      <fieldset disabled={locked}>
        <legend>Single-Phase Flow</legend>
        <label>
          Flow formulation
          <select
            aria-label="Flow formulation"
            value={formulation}
            onChange={(event) => choose(event.target.value as ConfigureFlow['formulation'])}
          >
            <option value="laminar">Laminar · Navier–Stokes</option>
            <option value="stokes" disabled={planarTransient}>
              Creeping · Stokes
            </option>
            {planar && (
              <option value="k_epsilon" disabled={planarTransient}>
                RANS k–ε · Elmer
              </option>
            )}
            <option value="rans">Turbulent Flow · RANS (OpenFOAM)</option>
          </select>
        </label>
        {formulation === 'k_epsilon' && (
          <p>
            Set initial k and ε, inlet intensity and turbulence length, and the wall distance for every
            no-slip edge.
          </p>
        )}
        {formulation === 'rans' && (
          <>
            <label>
              Turbulence model
              <select
                aria-label="Turbulence model"
                value={closure}
                onChange={(event) => selectClosure(event.target.value as Closure)}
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
            </label>
            {!canUse14 && <small>RNG and realizable k–ε require Foundation 14.</small>}
            <label>
              Inlet turbulence intensity (%)
              <input
                name="intensity"
                type="number"
                required
                min="1e-10"
                max="100"
                step="any"
                defaultValue={100 * (turbulence?.intensity ?? 0.05)}
              />
            </label>
            <label>
              Turbulence length (m)
              <input
                name="length"
                type="number"
                min="1e-12"
                max="1e6"
                step="any"
                required={!planar}
                defaultValue={turbulence?.length_m ?? ''}
                placeholder={planar ? 'Automatic' : undefined}
              />
            </label>
            <small>
              {planar && 'Automatic length is 7% of the inlet hydraulic length. '}Check y+ after solving
              with wall functions.
            </small>
          </>
        )}
        {!formId && (
          <button type="submit" disabled={formulation === 'rans' && !closures.includes(closure)}>
            Apply formulation
          </button>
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
  tetrahedral,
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
  tetrahedral: boolean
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
  const initial = (key: string, value: string | number) => draft?.[key] ?? value
  const fixed = draft?.fixed === undefined ? !!grid : draft.fixed === 'true'
  const version = initial('version', settings?.version ?? defaultVersion ?? '') as FoamVersion | ''
  const modelAvailable = !turbulence || version === '14' || originalClosures.includes(turbulence.closure)
  const [issue, fail] = useState('')
  return (
    <form
      className="scienceFields"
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
        const distribution = fixed ? { nx: read('nx'), ny: read('ny'), expansion_y: read('ratio') } : null
        if (distribution) {
          if (distribution.nx * distribution.ny > 100000)
            return fail('Reduce the mesh to at most 100,000 cells.')
          if (distribution.expansion_y !== 1 && (distribution.ny < 4 || distribution.ny % 2))
            return fail('Symmetric grading requires an even Y count of at least four.')
        }
        fail('')
        void commit({
          op: 'flow-backend',
          study,
          backend: 'openfoam',
          version: data.get('version') as FoamVersion,
          processes: read('processes'),
          distribution,
          cell_size_m: fixed || !data.get('spacing') ? null : read('spacing'),
          numerics: {
            linear_tolerance: read('linearTolerance'),
            linear_iterations: read('linearIterations'),
            nonorthogonal: read('nonorthogonal'),
            ...(transient
              ? {
                  outer_correctors: read('outerCorrectors'),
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
          {tetrahedral
            ? '3D flow with a Gmsh tetrahedral mesh checked by OpenFOAM.'
            : 'planar flow with a block mesh.'}
        </p>
        <label>
          Foundation version
          <select
            name="version"
            required
            value={version}
            onChange={(e) => edit({ ...draft, version: e.target.value })}
          >
            {!settings?.version && !defaultVersion && <option value="">Choose a version</option>}
            {settings?.version && !versions.includes(settings.version) && (
              <option value={settings.version}>{settings.version} · unavailable on this workstation</option>
            )}
            {versions.map((version) => (
              <option key={version} value={version}>
                {version}
                {version === defaultVersion ? ' · default for new studies' : ''}
              </option>
            ))}
          </select>
        </label>
        <label>
          MPI processes
          <input
            name="processes"
            type="number"
            min="1"
            max="8"
            step="1"
            required
            defaultValue={initial('processes', settings?.processes ?? 1)}
          />
        </label>
        <p>
          {turbulence ? foamClosureLabels[turbulence.closure] : 'Laminar flow'} · Set the formulation in
          Single-Phase Flow.
        </p>
        {!tetrahedral && (
          <label>
            <input
              type="checkbox"
              name="fixed"
              checked={fixed}
              onChange={(e) => edit({ ...draft, fixed: String(e.target.checked) })}
            />
            Specify cell counts
          </label>
        )}
        {fixed ? (
          <>
            <p>Use one axis-aligned rectangle. Y grading is symmetric about the centreline.</p>
            <label>
              X cells
              <input
                type="number"
                name="nx"
                required
                min="2"
                max="10000"
                defaultValue={initial('nx', grid?.nx ?? '')}
              />
            </label>
            <label>
              Y cells
              <input
                type="number"
                name="ny"
                required
                min="2"
                max="10000"
                defaultValue={initial('ny', grid?.ny ?? '')}
              />
            </label>
            <label>
              Y expansion ratio
              <input
                type="number"
                name="ratio"
                required
                min="1"
                max="100"
                step="any"
                defaultValue={initial('ratio', grid?.expansion_y ?? 1)}
              />
            </label>
          </>
        ) : (
          <label>
            {tetrahedral ? 'Maximum mesh size (m)' : 'Maximum cell size (m)'}
            <input
              name="spacing"
              defaultValue={initial('spacing', settings?.cell_size_m ?? '')}
              placeholder="Automatic"
              type="number"
              step="any"
              min="1e-12"
              max="1e6"
            />
          </label>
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
          <label>
            Linear residual tolerance
            <input
              name="linearTolerance"
              type="number"
              required
              min="1e-14"
              max=".1"
              step="any"
              defaultValue={initial('linearTolerance', numerics?.linear_tolerance ?? 1e-10)}
            />
          </label>
          <label>
            Maximum linear iterations
            <input
              name="linearIterations"
              type="number"
              required
              min="1"
              max="4000"
              defaultValue={initial('linearIterations', numerics?.linear_iterations ?? 1000)}
            />
          </label>
          <label>
            Non-orthogonal corrections
            <input
              name="nonorthogonal"
              type="number"
              required
              min="0"
              max="6"
              defaultValue={initial('nonorthogonal', numerics?.nonorthogonal ?? 0)}
            />
          </label>
          {transient ? (
            <>
              <label>
                PIMPLE outer corrections per time step
                <input
                  name="outerCorrectors"
                  type="number"
                  required
                  min="1"
                  max="8"
                  defaultValue={initial('outerCorrectors', numerics?.outer_correctors ?? 1)}
                />
              </label>
              <label>
                Pressure corrections per outer iteration
                <input
                  name="pressureCorrectors"
                  type="number"
                  required
                  min="1"
                  max="8"
                  defaultValue={initial('pressureCorrectors', numerics?.pressure_correctors ?? 2)}
                />
              </label>
            </>
          ) : (
            <>
              <label>
                SIMPLE convergence tolerance
                <input
                  name="residualTolerance"
                  type="number"
                  required
                  min="1e-14"
                  max=".1"
                  step="any"
                  defaultValue={initial('residualTolerance', numerics?.residual_tolerance ?? 1e-7)}
                />
              </label>
              <label>
                Maximum SIMPLE iterations
                <input
                  name="iterations"
                  type="number"
                  required
                  min="1"
                  max="6000"
                  defaultValue={initial('iterations', numerics?.iterations ?? 2000)}
                />
              </label>
              <label>
                Equation relaxation factor
                <input
                  name="relaxation"
                  type="number"
                  min="1e-9"
                  max="1"
                  step="any"
                  placeholder="Solver default"
                  defaultValue={initial('relaxation', numerics?.relaxation ?? '')}
                />
              </label>
            </>
          )}
        </details>
        {issue && <p role="alert">{issue}</p>}
        <button type="submit">Save OpenFOAM configuration</button>
        {settings && !turbulence && (!transient || tetrahedral) && (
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
