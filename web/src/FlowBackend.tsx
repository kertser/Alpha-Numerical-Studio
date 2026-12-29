import { useState } from 'react'
import type { FlowBackend } from '../../experiments/p2/contracts'

export type FoamSettings = Pick<FlowBackend, 'version' | 'processes' | 'cell_size_m' | 'distribution' | 'turbulence'>
type FoamVersion = NonNullable<FlowBackend['version']>
type Closure = NonNullable<FlowBackend['turbulence']>['closure']

export const foamClosureLabels = {
  k_epsilon: 'RANS k–ε',
  k_omega_sst: 'RANS k–ω SST',
  rng_k_epsilon: 'RANS RNG k–ε',
  realizable_k_epsilon: 'RANS realizable k–ε',
} satisfies Record<Closure, string>

const originalClosures: Closure[] = ['k_epsilon', 'k_omega_sst']
const foundation14Closures: Closure[] = [...originalClosures, 'rng_k_epsilon', 'realizable_k_epsilon']

export function FlowSettings({
  settings,
  versions,
  defaultVersion,
  transient,
  tetrahedral,
  study,
  locked,
  dirty,
  commit,
}: {
  settings?: FoamSettings
  versions: FoamVersion[]
  defaultVersion?: FoamVersion
  transient: boolean
  tetrahedral: boolean
  study: string
  locked: boolean
  dirty: (changed: boolean) => void
  commit: (change: FlowBackend) => unknown
}) {
  const grid = settings?.distribution
  const turbulence = settings?.turbulence
  const [fixed, setFixed] = useState(!!grid)
  const [version, setVersion] = useState<FoamVersion | ''>(settings?.version ?? defaultVersion ?? '')
  const [model, setModel] = useState<Closure | 'laminar'>(turbulence?.closure || 'laminar')
  const closures = version === '14' ? foundation14Closures : originalClosures
  const modelAvailable = model === 'laminar' || closures.includes(model)
  const [issue, fail] = useState('')
  return (
    <form
      className="scienceFields"
      onChange={() => dirty(true)}
      onSubmit={(e) => {
        e.preventDefault()
        const data = new FormData(e.currentTarget)
        const read = (key: string) => Number(data.get(key))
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
          turbulence:
            model === 'laminar'
              ? null
              : {
                  closure: model,
                  intensity: read('intensity'),
                  length_m: data.get('length') ? read('length') : null,
                },
        })
      }}
    >
      <fieldset disabled={locked}>
        <legend>Finite volume · OpenFOAM Foundation</legend>
        <p>{transient ? 'Time-dependent' : 'Stationary'} {tetrahedral ? '3D flow with a Gmsh tetrahedral mesh checked by OpenFOAM.' : 'planar flow with a block mesh.'}</p>
        <label>
          Foundation version
          <select name="version" required value={version} onChange={(e) => setVersion(e.target.value as FoamVersion | '')}>
            {!settings?.version && !defaultVersion && <option value="">Choose a version</option>}
            {settings?.version && !versions.includes(settings.version) && (
              <option value={settings.version}>{settings.version} · unavailable on this workstation</option>
            )}
            {versions.map((version) => (
              <option key={version} value={version}>
                {version}{version === defaultVersion ? ' · default for new studies' : ''}
              </option>
            ))}
          </select>
        </label>
        <label>
          MPI processes
          <input name="processes" type="number" min="1" max="8" step="1" required
            defaultValue={settings?.processes ?? 1} />
        </label>
        <label>
          OpenFOAM flow model
          <select value={model} onChange={(e) => setModel(e.target.value as Closure | 'laminar')}>
            <option value="laminar">Laminar</option>
            {model !== 'laminar' && !modelAvailable && (
              <option value={model} disabled>{foamClosureLabels[model]} · requires Foundation 14</option>
            )}
            {closures.map((key) => <option key={key} value={key}>{foamClosureLabels[key]}</option>)}
          </select>
        </label>
        {model !== 'laminar' && (
          <>
            <label>
              Inlet intensity (fraction)
              <input
                type="number"
                name="intensity"
                required
                min="1e-12"
                max="1"
                step="any"
                defaultValue={turbulence?.intensity ?? 0.05}
              />
            </label>
            <label>
              Turbulence length (m)
              <input
                type="number"
                name="length"
                min="1e-12"
                max="1e6"
                step="any"
                required={tetrahedral}
                placeholder={tetrahedral ? undefined : 'Automatic'}
                defaultValue={turbulence?.length_m ?? ''}
              />
            </label>
            <p>
              {!tetrahedral && 'Automatic length is 7% of the inlet hydraulic length. '}
              Check wall y+ for the selected mesh. These closures use OpenFOAM wall functions.
            </p>
          </>
        )}
        {!tetrahedral && <label>
          <input type="checkbox" checked={fixed} onChange={(e) => setFixed(e.target.checked)} />
          Specify cell counts
        </label>}
        {fixed ? (
          <>
            <p>Use one axis-aligned rectangle. Y grading is symmetric about the centreline.</p>
            <label>
              X cells
              <input type="number" name="nx" required min="2" max="10000" defaultValue={grid?.nx} />
            </label>
            <label>
              Y cells
              <input type="number" name="ny" required min="2" max="10000" defaultValue={grid?.ny} />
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
                defaultValue={grid?.expansion_y ?? 1}
              />
            </label>
          </>
        ) : (
          <label>
            {tetrahedral ? 'Maximum mesh size (m)' : 'Maximum cell size (m)'}
            <input
              name="spacing"
              defaultValue={settings?.cell_size_m ?? ''}
              placeholder="Automatic"
              type="number"
              step="any"
              min="1e-12"
              max="1e6"
            />
          </label>
        )}
        {issue && <p role="alert">{issue}</p>}
        <button type="submit">{settings ? 'Apply OpenFOAM settings' : 'Use OpenFOAM'}</button>
        {settings && (!transient || tetrahedral) && (
          <button type="button" onClick={() => commit({ op: 'flow-backend', study, backend: 'elmer' })}>
            Use Elmer laminar flow
          </button>
        )}
      </fieldset>
    </form>
  )
}
