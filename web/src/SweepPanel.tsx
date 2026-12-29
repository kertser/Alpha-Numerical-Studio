import { useEffect, useState } from 'react'
import type { ConfigureSweep } from '../../experiments/p2/contracts'
import type { Row } from './api'
import type { SymbolRow } from './Expressions'

export type Sweep = Pick<ConfigureSweep, 'mode' | 'axes'> & { cases: Record<string, string>[] }

export function SweepPanel({
  plan,
  study,
  revision,
  parameters,
  runs,
  disabled,
  ready,
  save,
  run,
  select,
}: {
  plan: Sweep
  study: string
  revision: number
  parameters: SymbolRow[]
  runs: Row[]
  disabled: boolean
  ready: boolean
  save: (change: ConfigureSweep) => Promise<void>
  run: (index: number) => Promise<boolean>
  select: (id: string) => void
}) {
  const [mode, setMode] = useState(plan.mode)
  const [axes, setAxes] = useState(() =>
    plan.axes.map((axis) => ({ name: axis.name, text: axis.values.join('\n') })),
  )
  const [auto, setAuto] = useState(false)
  const [inFlight, setInFlight] = useState(false)
  const current = plan.cases.map((_, index) =>
    runs.find((item) => item.rev === revision && item.sweep?.index === index),
  )
  const pending = current.findIndex((item) => !item)
  const active = runs.some((item) => ['queued', 'running', 'stopping', 'unknown'].includes(item.status))
  const stopped = current.some((item) => item?.status === 'cancelled' || item?.status === 'stopping')
  const options = parameters
    .map(({ name }) => name)
    .filter((name) => !axes.some((axis) => axis.name === name))
  const proposed = axes.map((axis) => ({
    name: axis.name,
    values: axis.text
      .split('\n')
      .map((value) => value.trim())
      .filter(Boolean),
  }))
  const draft = mode !== plan.mode || JSON.stringify(proposed) !== JSON.stringify(plan.axes)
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
      if (!(await run(index))) setAuto(false)
    } finally {
      setInFlight(false)
    }
  }

  useEffect(() => {
    if (!auto || inFlight || active) return
    if (pending < 0 || stopped || draft || !ready) setAuto(false)
    else if (!disabled) void start(pending)
  }, [auto, inFlight, active, pending, stopped, ready, disabled, draft])

  return (
    <details className="sweepPanel" open={plan.cases.length > 0 || undefined}>
      <summary>Parametric sweep{plan.cases.length ? ' · ' + plan.cases.length + ' cases' : ''}</summary>
      {parameters.length === 0 ? (
        <p>Add a global parameter before configuring a sweep.</p>
      ) : (
        <>
          <p>Each case rebuilds the geometry and mesh. Changed assignments are flagged for review.</p>
          <fieldset disabled={disabled || active || auto}>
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
            </div>
          </fieldset>
        </>
      )}
      {!!plan.cases.length && (
        <>
          <div className="row">
            {auto ? (
              <button onClick={() => setAuto(false)}>Pause after this case</button>
            ) : pending < 0 ? (
              <small>All cases attempted</small>
            ) : (
              <button
                disabled={disabled || active || draft || !ready || stopped}
                onClick={() => setAuto(true)}
              >
                {current.some(Boolean) ? 'Resume pending cases' : 'Run all cases'}
              </button>
            )}
          </div>
          <ol aria-label="Sweep cases">
            {plan.cases.map((parameters, index) => {
              const attempt = current[index]
              const status = attempt?.convergence || attempt?.status || 'Pending'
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
                    {attempt?.convergence !== 'converged' && (
                      <button
                        disabled={disabled || active || auto || inFlight || draft || !ready}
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
