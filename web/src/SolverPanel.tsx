import { EngineeringField } from './EngineeringForm'
import { useEffect, useState } from 'react'
import type { ConfigureCoupling, ConfigureSolver } from '../../experiments/p2/contracts'
import type { Job } from './Science'

export type Settings = Omit<Required<ConfigureSolver>, 'op' | 'study' | 'species_interface' | 'load_increments'> & {
  title: string
  node?: string
  species_interface?: string
  load_increments?: number
}
export type Progress = {
  domain_history?: import('./DomainMonitor').History
  heat_history?: Record<string, import('./BoundaryHeatMonitor').HeatSamples>
  started?: number
  seconds?: number
  phase?: string
  fraction?: number
  message?: string
  iteration?: number
  equation?: string
  changes?: [string, string, number, number][]
  log?: string[]
  warnings?: string[]
}

export type CouplingSettings = Omit<ConfigureCoupling, 'op' | 'study'> & { minimum: number }

export function CouplingPanel({
  settings,
  study,
  apply,
  dirty,
  locked,
}: {
  settings: CouplingSettings
  study: string
  apply: (change: ConfigureCoupling) => void
  dirty: (value: boolean) => void
  locked: boolean
}) {
  return (
    <details>
      <summary>Stationary coupling · up to {settings.iterations} iterations</summary>
      <form
        onChange={() => dirty(true)}
        onReset={() => dirty(false)}
        onSubmit={(e) => {
          e.preventDefault()
          const data = new FormData(e.currentTarget)
          apply({
            op: 'configure-coupling',
            study,
            iterations: Number(data.get('iterations')),
            tolerance: Number(data.get('tolerance')),
            relaxation: Number(data.get('relaxation')),
          })
        }}
      >
        <fieldset className="engineering-form" disabled={locked}>
          <small>
            These limits apply to the outer iteration across coupled equations. Each solver has its own
            convergence settings.
          </small>
          <EngineeringField label="Maximum coupling iterations">
            <input
              type="number"
              required
              name="iterations"
              min={settings.minimum}
              max={1000}
              defaultValue={settings.iterations}
            />
          </EngineeringField>
          <EngineeringField label="Coupling tolerance">
            <input
              type="number"
              required
              name="tolerance"
              step="any"
              min={1e-14}
              max={1e-6}
              defaultValue={settings.tolerance}
            />
          </EngineeringField>
          <EngineeringField label="Coupling relaxation">
            <input
              type="number"
              required
              name="relaxation"
              step="any"
              min={Number.MIN_VALUE}
              max={1}
              defaultValue={settings.relaxation}
            />
          </EngineeringField>
          <small>
            Relaxation 1 applies the full update. Lower values can change convergence. Check the residuals.
          </small>
          <div className="row">
            <button type="submit" className="primary">
              Apply coupling
            </button>
            <button type="reset">Discard edits</button>
          </div>
        </fieldset>
      </form>
    </details>
  )
}

export function SolverPanel({
  settings,
  transient,
  study,
  apply,
  cancel,
  dirty,
  locked,
}: {
  settings: Settings
  transient: boolean
  study: string
  apply: (c: ConfigureSolver) => void
  cancel: () => void
  dirty: (v: boolean) => void
  locked: boolean
}) {
  const [draft, set] = useState(settings)
  const change = (next: Partial<Settings>) => {
    dirty(true)
    set({ ...draft, ...next })
  }
  const number = (
    key: 'iterations' | 'limit' | 'nonlinear' | 'tolerance' | 'load_increments',
    label: string,
    min: number,
    max: number,
  ) => (
    <EngineeringField label={label}>
      <input
        type="number"
        required
        min={min}
        max={max}
        step={min < 1 && min !== 0 ? 'any' : 1}
        value={draft[key] !== undefined && Number.isFinite(draft[key]) ? draft[key] : ''}
        onChange={(e) => change({ [key]: e.target.valueAsNumber })}
      />
    </EngineeringField>
  )
  return (
    <form
      onKeyDown={(e) => {
        if (e.key === 'Escape') {
          e.preventDefault()
          cancel()
        }
      }}
      onSubmit={(e) => {
        e.preventDefault()
        const { title, node, ...options } = draft
        apply({ ...options, study, op: 'configure-solver' })
      }}
    >
      <fieldset className="engineering-form" disabled={locked}>
        <legend>
          {draft.title} · {transient ? 'time dependent' : 'stationary'}
        </legend>
        <EngineeringField label="Linear system">
          <select
            value={draft.linear}
            onChange={(e) => change({ linear: e.target.value as Settings['linear'] })}
          >
            <option value="auto">Automatic</option>
            <option value="direct">Direct · UMFPACK</option>
            <option value="iterative">Iterative · ILU(1)</option>
          </select>
        </EngineeringField>
        {draft.linear === 'auto' && (
          <small>
            Direct below 150,000 unknowns. Iterative controls apply above this threshold and at equality.
          </small>
        )}
        {draft.linear !== 'direct' && (
          <>
            <EngineeringField label="Krylov method">
              <select
                value={draft.method}
                onChange={(e) => change({ method: e.target.value as Settings['method'] })}
              >
                <option>BiCGStabl</option>
                <option>GMRES</option>
              </select>
            </EngineeringField>
            {number('tolerance', 'Relative tolerance', 1e-14, 1e-10)}
            {number('iterations', 'Maximum iterations', 1, 10000)}
          </>
        )}
        <details>
          <summary>Nonlinear convergence</summary>
          {number('nonlinear', 'Relative tolerance', 1e-14, 1e-7)}
          {number('limit', 'Iteration limit · 0 uses interface default', 0, 1000)}
          {draft.load_increments !== undefined && <>
            {number('load_increments', 'Load increments', 1, 24)}
            <small>Advance mechanical loads and prescribed displacements in equal increments.
              Each solve starts from the previous converged field. Results opens the full-load field.</small>
          </>}
        </details>
        <small>Tolerances are dimensionless. Settings apply to {draft.title} in this study.</small>
        <div className="engineering-actions scienceApply">
          <button className="primary" type="submit">
            Apply solver
          </button>
          <button type="button" onClick={cancel}>
            Cancel
          </button>
        </div>
      </fieldset>
    </form>
  )
}

export function Monitor({ job, live, expanded }: { job: Job; live: boolean; expanded: boolean }) {
  const progress = job.result?.monitor || job.progress
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    if (live) {
      const id = setInterval(() => setNow(Date.now()), 1000)
      return () => clearInterval(id)
    }
  }, [live])
  const changes = progress?.changes || []
  const series = Array.from(new Set(changes.map(([eq, kind]) => eq + ' · ' + kind)))
  const elapsed =
    progress?.seconds ??
    (live && progress?.started ? Math.max(0, now / 1000 - progress.started) : undefined)
  return (
    <details className="solverMonitor" open={expanded || live}>
      <summary>
        Solver monitor · {job.status}
        {elapsed != null ? ' · ' + elapsed.toFixed(1) + ' s' : ''}
      </summary>
      {live && <progress aria-label="Execution in progress" value={progress?.fraction} max={1} />}
      {live && progress?.message && <div role="status">{progress.message}</div>}
      <div>
        {live ? progress?.phase : job.status} {progress?.equation} {progress?.iteration}
      </div>
      {series.map((key) => {
        const samples = changes.filter(([eq, k]) => eq + ' · ' + k === key)
        const logs = samples.map((r) => (r[3] > 0 ? Math.log10(r[3]) : NaN))
        const finite = logs.filter(Number.isFinite),
          lo = Math.floor(Math.min(...finite)),
          hi = Math.max(lo + 1, Math.ceil(Math.max(...finite)))
        const xy = (y: number, i: number) => [
          45 + (205 * i) / Math.max(1, samples.length - 1),
          8 + (64 * (hi - y)) / (hi - lo),
        ]
        return (
          <section key={key}>
            <b>{key}</b>
            {finite.length > 0 && (
              <svg
                viewBox="0 0 260 94"
                width="100%"
                role="img"
                aria-label="Elmer ComputeChange RELC · logarithmic scale by observation"
              >
                <path d="M44 8V73H255" stroke="#98adbe" fill="none" />
                <g fill="#425773" fontSize="10">
                  <text x={1} y={12}>
                    1e{hi}
                  </text>
                  <text x={1} y={74}>
                    1e{lo}
                  </text>
                  <text x={80} y={89}>
                    Observation order →
                  </text>
                </g>
                {logs.map(
                  (y, i) =>
                    Number.isFinite(y) && (
                      <g key={i}>
                        {Number.isFinite(logs[i - 1]) && (
                          <polyline
                            points={[xy(logs[i - 1], i - 1), xy(y, i)].join(' ')}
                            fill="none"
                            stroke="#0a8194"
                            strokeWidth="1.5"
                          />
                        )}
                        <circle cx={xy(y, i)[0]} cy={xy(y, i)[1]} r={2.5} fill="#0a8194">
                          <title>
                            Iteration {samples[i][2]} · RELC {samples[i][3]}
                          </title>
                        </circle>
                      </g>
                    ),
                )}
              </svg>
            )}
            <small>
              Iteration {samples.at(-1)![2]} · RELC {samples.at(-1)![3].toExponential(3)}
            </small>
          </section>
        )
      })}
      <p>
        {changes.length
          ? 'Elmer ComputeChange · relative change, positive values on log axes. NS nonlinear, SS steady state. Last 160 observations.'
          : 'No relative change samples reported yet.'}
      </p>
      {progress?.warnings?.map((w, i) => (
        <p key={i} className="warning">
          {w}
        </p>
      ))}
      {progress?.log && (
        <details>
          <summary>Native output · last 40 lines</summary>
          <pre>{progress.log.join('\n')}</pre>
        </details>
      )}
    </details>
  )
}
