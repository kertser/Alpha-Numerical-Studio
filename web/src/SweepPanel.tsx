import { useState } from 'react'
import type { ConfigureSweep, ControlSweep } from '../../experiments/p2/contracts'
import type { Row } from './api'
import type { SymbolRow } from './Expressions'

export type Sweep = Pick<ConfigureSweep, 'mode' | 'axes'> & {
  cases: Record<string, string>[]
  transient?: boolean
  harmonic?: boolean
  queue?: {
    study: string
    revision: number
    status: 'running' | 'paused' | 'completed' | 'cancelled'
    run?: string
    reason?: string
  } | null
}

export type SweepDraft = {
  mode: Sweep['mode']
  axes: { name: string; text: string }[]
}

export function sweepDraft(plan: Sweep): SweepDraft {
  return { mode: plan.mode, axes: plan.axes.map((axis) => ({ name: axis.name, text: axis.values.join('\n') })) }
}

function definitions(axes: SweepDraft['axes']) {
  return axes.map((axis) => ({
    name: axis.name,
    values: axis.text.split('\n').map((value) => value.trim()).filter(Boolean),
  }))
}

export function sweepChanged(plan: Sweep, draft: SweepDraft) {
  return draft.mode !== plan.mode || JSON.stringify(definitions(draft.axes)) !== JSON.stringify(plan.axes)
}

export function SweepPanel({
  plan,
  study,
  revision,
  parameters,
  runs,
  disabled,
  ready,
  editor,
  edit,
  save,
  run,
  select,
  queueCommand,
  repair,
}: {
  plan: Sweep
  study: string
  revision: number
  parameters: SymbolRow[]
  runs: Row[]
  disabled: boolean
  ready: boolean
  editor?: SweepDraft
  edit: (draft?: SweepDraft) => void
  save: (change: ConfigureSweep) => Promise<void>
  run: (index: number) => Promise<boolean>
  select: (id: string) => void
  queueCommand: (action: ControlSweep['action'], study: string) => Promise<void>
  repair: (run: string) => void
}) {
  const values = editor ?? sweepDraft(plan)
  const { axes, mode } = values
  const setAxes = (axes: SweepDraft['axes']) => edit({ ...values, axes })
  const setMode = (mode: SweepDraft['mode']) => edit({ ...values, mode })
  const [inFlight, setInFlight] = useState(false)
  const queue = plan.queue
  const queueRunning = queue?.status === 'running'
  const paused = queue?.status === 'paused'
  const current = plan.cases.map((_, index) =>
    runs.find((item) => item.rev === revision && item.sweep?.index === index),
  )
  const pending = current.findIndex((item) => !item)
  const active = runs.some((item) => ['queued', 'running', 'stopping', 'unknown'].includes(item.status))
  const options = parameters
    .map(({ name }) => name)
    .filter((name) => !axes.some((axis) => axis.name === name))
  const proposed = definitions(axes)
  const draft = sweepChanged(plan, values)
  function savePlan() {
    const valid: ConfigureSweep['axes'] = []
    for (const row of proposed) {
      const [first, ...rest] = row.values
      if (!first) return
      valid.push({ name: row.name, values: [first, ...rest] })
    }
    void save({ op: 'configure-sweep', study, mode, axes: valid })
  }

  async function start(index: number) {
    setInFlight(true)
    try {
      await run(index)
    } finally {
      setInFlight(false)
    }
  }

  return (
    <details className="sweepPanel" open={plan.cases.length > 0 || draft || undefined}>
      <summary>Parametric sweep{plan.cases.length ? ' · ' + plan.cases.length + ' cases' : ''}</summary>
      {parameters.length === 0 ? (
        <p>Add a global parameter before configuring a sweep.</p>
      ) : (
        <>
          <p>Each case rebuilds the geometry and mesh. Changed assignments are flagged for review.
            {plan.transient && ' Each case records its own time schedule.'}
            {plan.harmonic && ' Each case records its own frequencies.'}</p>
          <fieldset disabled={disabled}>
            <legend>Case definitions</legend>
            <label className="row">
              Combinations
              <select value={mode} onChange={(event) => setMode(event.target.value as Sweep['mode'])}>
                <option value="paired">Paired in list order</option>
                <option value="cartesian">Cartesian product</option>
              </select>
            </label>
            {axes.map((axis, index) => (
              <div className="sweepAxis" key={axis.name}>
                <label>
                  {axis.name} · one expression per line
                  <textarea
                    value={axis.text}
                    rows={2}
                    onChange={(event) =>
                      setAxes(
                        axes.map((row, i) => (i === index ? { ...row, text: event.target.value } : row)),
                      )
                    }
                  />
                </label>
                <button
                  aria-label={'Remove ' + axis.name}
                  onClick={() => setAxes(axes.filter((_, i) => i !== index))}
                >
                  Remove
                </button>
              </div>
            ))}
            <div className="row">
              {!!options.length && axes.length < 4 && (
                <select
                  aria-label="Add sweep parameter"
                  value=""
                  onChange={(event) => setAxes([...axes, { name: event.target.value, text: '' }])}
                >
                  <option value="" disabled>
                    Add parameter…
                  </option>
                  {options.map((name) => (
                    <option key={name}>{name}</option>
                  ))}
                </select>
              )}
              <button disabled={!draft || proposed.some((axis) => !axis.values.length)} onClick={savePlan}>
                Save sweep
              </button>
              {draft && <button onClick={() => edit()}>Discard sweep edits</button>}
            </div>
          </fieldset>
        </>
      )}
      {(!!plan.cases.length || queueRunning || paused) && (
        <>
          <div className="row">
            {queueRunning && queue ? (
              <button disabled={disabled} onClick={() => void queueCommand('pause', queue.study)}>Pause after this case</button>
            ) : paused && queue ? (
              <button disabled={disabled || active || draft || !ready} onClick={() => void queueCommand('resume', queue.study)}>Resume queue</button>
            ) : pending < 0 ? (
              <small>All cases attempted</small>
            ) : (
              <button
                disabled={disabled || active || draft || !ready}
                onClick={() => void queueCommand('run', study)}
              >
                {current.some(Boolean) ? 'Resume pending cases' : 'Run all cases'}
              </button>
            )}
            {(queueRunning || paused) && queue && (
              <button disabled={disabled} onClick={() => void queueCommand('cancel', queue.study)}>Cancel queue</button>
            )}
          </div>
          {(queueRunning || paused) && queue && (
            <p role="status">Queue {paused ? 'paused' : 'running'} · model revision {queue.revision}</p>
          )}
          <ol aria-label="Sweep cases">
            {plan.cases.map((parameters, index) => {
              const attempt = current[index]
              const status = attempt?.repairable ? 'Review selections' : attempt?.convergence || attempt?.status || 'Pending'
              return (
                <li key={index}>
                  <div>
                    <span>
                      {Object.entries(parameters)
                        .map(([name, value]) => name + ' = ' + value)
                        .join(' · ')}
                    </span>
                    <small>{status}</small>
                  </div>
                  <div className="row">
                    {attempt && <button onClick={() => select(attempt.run)}>Inspect</button>}
                    {attempt?.repairable && (
                      <button disabled={disabled} onClick={() => repair(attempt.run)}>Repair selections</button>
                    )}
                    {attempt?.convergence !== 'converged' && (
                      <button
                        disabled={disabled || active || queueRunning || inFlight || draft || !ready}
                        onClick={() => void start(index)}
                      >
                        {attempt ? 'Retry case' : 'Run case'}
                      </button>
                    )}
                  </div>
                </li>
              )
            })}
          </ol>
        </>
      )}
    </details>
  )
}
