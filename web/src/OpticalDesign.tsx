import { useState } from 'react'
import type { OpticalBound, OpticalSearch } from '../../experiments/p2/contracts'
import { download } from './api'
import { PropertyFacts } from './EngineeringForm'
import { describe, reading, XYChart } from './ScientificChart'

export type DesignOptions = {
  issue?: string
  detectors: {id: string; label: string}[]
  parameters: { name: string; unit: string; fields: string[]; maximum: number; value: number }[]
}

export function readDesign(data: FormData, options?: DesignOptions): OpticalSearch | string | null {
  if (!data.has('design')) return null
  const read = (key: string) => Number(data.get(key))
  const bounds: OpticalBound[] = []
  for (const [i, p] of (options?.parameters || []).entries()) {
    if (!data.has('vary' + i)) continue
    const lower = read('lower' + i)
    const upper = read('upper' + i)
    if (lower >= upper || (lower === 0 && p.unit !== '1') || lower > p.value || upper < p.value)
      return 'Check ' + p.name + '. Use increasing bounds that include the current value.' +
        (p.unit === '1' ? '' : ' Both must be positive.')
    bounds.push({ name: p.name, lower, upper })
  }
  if (!bounds.length || bounds.length > 4) return 'Select one to four design parameters.'
  if (read('evaluations') <= bounds.length) return 'Allow at least one more evaluation than the number of parameters.'
  if (read('batches') < 4 || read('packets') < read('trialPackets'))
    return 'Use at least four final batches and at least as many packets per line as in a trial.'
  const goal = data.get('goal')
  return { goal: goal === 'minimize' || goal === 'target' ? goal : 'maximize', detector: String(data.get('objective')),
    target_W: goal === 'target' ? read('target') : 0, bounds: [bounds[0], ...bounds.slice(1)],
    evaluations: read('evaluations'), packets: read('trialPackets'), tolerance: read('tolerance') }
}

export function DesignForm({ options, saved }: { options: DesignOptions; saved?: OpticalSearch | null }) {
  const [enabled, enable] = useState(!!saved)
  const [goal, setGoal] = useState(saved?.goal || 'maximize')
  const [vary, setVary] = useState(() => new Set(saved?.bounds.map(b => b.name)))
  const { parameters, detectors } = options
  const ready = !!parameters.length && !!detectors.length
  const missing = saved?.bounds.filter(b => !parameters.some(p => p.name === b.name))
  return <fieldset>
    <legend>Optical optimization</legend>
    {(!ready || enabled) && <p>{options.issue || (detectors.length
      ? 'Use a global parameter directly for mirror or diffuse reflectance, source power or cone half-angle. Keep geometry fixed.'
      : 'Assign a detector to set an objective.')}</p>}
    {(ready || saved) && <label>
      <input type="checkbox" name="design" checked={enabled} onChange={e => enable(e.target.checked)} />
      Optimize detector power
    </label>}
    <div hidden={!enabled}><fieldset disabled={!enabled}>
      <label>Objective detector
        <select name="objective" required defaultValue={saved?.detector || detectors[0]?.id}>
          <option value="">Select a detector</option>
          {detectors.map(d => <option key={d.id} value={d.id}>{d.label}</option>)}
        </select>
      </label>
      <label>Goal
        <select name="goal" value={goal} onChange={e => setGoal(e.target.value as OpticalSearch['goal'])}>
          <option value="maximize">Maximize</option><option value="minimize">Minimize</option>
          <option value="target">Reach target</option>
        </select>
      </label>
      <div hidden={goal !== 'target'}><label>Target (W)
        <input type="number" name="target" step="any" required disabled={goal !== 'target'} min={-1e12} max={1e12}
          defaultValue={saved?.target_W} />
      </label></div>
      <h4>Design parameters</h4>
      {!!missing?.length && <p role="alert">Unavailable parameters will be removed on Apply. Check {missing.map(b => b.name).join(', ')}.</p>}
      {parameters.map((p, i) => {
        const bound = saved?.bounds.find(b => b.name === p.name)
        const on = vary.has(p.name)
        return <div key={p.name}>
          <label><input type="checkbox" name={'vary' + i} checked={on}
            onChange={e => {
              const next = new Set(vary)
              if (e.target.checked) next.add(p.name)
              else next.delete(p.name)
              setVary(next)
            }} />{p.name} · {p.unit === '1' ? describe(p.value) : reading(p.value, p.unit)}</label>
          <div hidden={!on}><fieldset disabled={!on}>
            <p>{p.fields.join(', ')}</p>
            {(['lower', 'upper'] as const).map(key => <label key={key}>
              {key === 'lower' ? 'Lower bound' : 'Upper bound'}
              <input type="number" name={key + i} disabled={!on} step="any" required min={0} max={p.maximum}
                defaultValue={bound?.[key]} />
            </label>)}
          </fieldset></div>
        </div>
      })}
      <h4>Search budget</h4>
      <label>Evaluations<input name="evaluations" type="number" min={3} max={64} required defaultValue={saved?.evaluations ?? 18} /></label>
      <label>Packets per line and trial<input name="trialPackets" type="number" min={100} max={100000} step={4} required
        defaultValue={saved?.packets ?? 4000} /></label>
      <label>Range tolerance<input name="tolerance" type="number" min={.00001} max={.25} step="any" required
        defaultValue={saved?.tolerance ?? .005} /></label>
      <p>{vary.size > 1 ? 'Bounded Nelder–Mead' : 'Golden-section search'} uses a common seed.
        Tolerance is a fraction of each parameter range. A final trace checks the best trial at the full packet count.
        Original parameter values stay unchanged.</p>
    </fieldset></div>
  </fieldset>
}

type Trial = { parameters: Record<string, number>; power_W: number; standard_error_W: number }
export type DesignResult = {
  units?: Record<string, string>; parameters: string[]; detector: string; lower: number[]; upper: number[]
  goal: OpticalSearch['goal']; target_W: number | null; history: Trial[]
  converged: boolean; optimum: Trial & { packets: number }; tolerance: number; packets_per_line: number
}

export function DesignReport({ search, run, artifact }: { search: DesignResult; run: string; artifact: string }) {
  const { optimum, parameters, history, target_W } = search
  const [index, select] = useState(0)
  const series = [{ label: 'Trial power', samples: history.map((r,i) => ({coordinate: i + 1, value: r.power_W})) }]
  if (target_W !== null) series.push({ label: 'Target', samples: history.map((_,i) => ({coordinate: i + 1, value: target_W})) })
  const name = (n: string) => search.units?.[n] && search.units[n] !== '1' ? n + ' (' + search.units[n] + ')' : n
  const rows = (sample: Trial): [string, string][] => parameters.map(n => [name(n), describe(sample.parameters[n])])
  function csv() {
    const rows = [['run','artifact','goal','target_W','evaluation',...parameters.map(name),'power_W','standard_error_W','converged'],
      ...[...history, optimum].map((r,i) => [run, artifact, search.goal, target_W, i === history.length ? 'final' : i + 1,
        ...parameters.map(n => r.parameters[n]), r.power_W, r.standard_error_W, search.converged])]
    download(new Blob([rows.map(row => row.join(',')).join('\r\n')], {type: 'text/csv'}), run + '-optimization.csv')
  }
  return <section aria-label="Optical optimization">
    <div className="report-tools"><h3>Optical optimization</h3>
      <button onClick={csv}>Export trials CSV</button>
    </div>
    <PropertyFacts rows={[
      ['Objective', search.detector + ' · ' + (target_W === null ? search.goal : 'target ' + reading(target_W, 'W'))],
      ['Search', (search.converged ? 'Parameter tolerance reached' : 'Budget reached without convergence') + ' · ' + history.length + ' trials'],
      ...rows(optimum), ['Final power', reading(optimum.power_W, 'W')],
      ['Standard error', reading(optimum.standard_error_W, 'W')],
      ...(target_W === null ? [] : [['Final − target', reading(optimum.power_W - target_W, 'W')] as [string, string]]),
    ]}/>
    <p>The fields below use the final trace with {optimum.packets.toLocaleString()} packets. The project keeps its original values.
      Check the design with a different seed to assess sampling sensitivity.</p>
    <XYChart label="Optimization trials" argument="Evaluation" argumentUnit="" unit="W" integerTicks markSamples
      series={series} active={index} select={select} logarithmic={false} />
    <PropertyFacts rows={[[`Trial ${index + 1} of ${history.length}`, reading(history[index].power_W, 'W')],
      ['Trial standard error', reading(history[index].standard_error_W, 'W')], ...rows(history[index])]} />
  </section>
}
