import { EngineeringField } from './EngineeringForm'
import { useEffect, useRef, useState } from 'react'
import type { SpatialSamples } from '../../experiments/p2/contracts'
import { download, explain, type Client } from './api'
import { resultTable, type Profile } from './analysisReport'
import { describe, ProfileChart } from './ScientificChart'
import type { ProfileAnalysis } from '../../experiments/p2/contracts'
import type { AnalysisDraft } from './AnalysisWorkbench'

type Address = Pick<
  SpatialSamples,
  'run' | 'artifact' | 'revision' | 'mesh' | 'frame' | 'field' | 'checksum' | 'name' | 'derived'
>
export function SpatialProbe({
  client,
  address,
  unit,
  initial,
  onAnalyze,
}: {
  client: Client
  address: Address
  unit: string
  initial: number[]
  onAnalyze?: (draft: AnalysisDraft) => void
}) {
  const [line, setLine] = useState(false)
  const [output, report] = useState<Profile>()
  const [evaluated, setEvaluated] = useState<ProfileAnalysis>()
  const [active, select] = useState(0)
  const [failure, fail] = useState('')
  const [busy, wait] = useState(false)
  const running = useRef<AbortController | null>(null)
  useEffect(() => () => running.current?.abort(), [])

  const sample = output?.samples[active]
  const coverage = output?.samples.filter((row) => row.value !== null).length
  function exportProfile() {
    if (!output) return
    const {rows, headings: columns} = output.elements
      ? resultTable({kind: 'profile', primary: output})
      : {
          rows: output.samples.map(row => [row.distance_m, ...row.xyz_m, row.value ?? '']),
          headings: ['distance_m', 'x_m', 'y_m', 'z_m', `value (${unit})`],
        }
    // Include the exact query so the CSV can be interpreted independently of the displayed plot.
    const context = ['run', 'revision', 'frame', 'artifact', 'quantity', 'method']
    const provenance = [
      output.source.run,
      output.source.revision,
      output.source.quantity.frame,
      output.source.artifact,
      address.name,
      output.method,
    ]
    const csv = [[...context, ...columns], ...rows.map((row) => [...provenance, ...row])]
      .map((row) => row.map((value) => '"' + String(value).replaceAll('"', '""') + '"').join(','))
      .join('\n')
    download(new Blob([csv], { type: 'text/csv' }), address.run + '-spatial-samples.csv')
  }
  return (
    <details className="spatial-probe">
      <summary>Coordinate probe or line profile</summary>
      <form
        onSubmit={async (event) => {
          event.preventDefault()
          if (running.current) return
          const data = new FormData(event.currentTarget)
          const coordinate = (key: string) => Number(data.get(key))
          const point = (prefix: string): [number, number, number] => [
            coordinate(prefix + 'x'),
            coordinate(prefix + 'y'),
            coordinate(prefix + 'z'),
          ]
          const signal = new AbortController()
          const spec: ProfileAnalysis = {
            kind: 'profile', source: address, start_m: point('a'),
            end_m: line ? point('b') : undefined, count: line ? Number(data.get('count')) : undefined,
          }
          running.current = signal
          wait(true)
          fail('')
          try {
            const result = await client.query<Profile>(
              {
                op: 'spatial-samples',
                ...address,
                start_m: spec.start_m,
                end_m: spec.end_m,
                count: spec.count,
              },
              signal.signal,
            )
            if (!signal.signal.aborted) {
              report(result)
              setEvaluated(spec)
              select(0)
            }
          } catch (e) {
            if (!signal.signal.aborted) fail(explain(e))
          } finally {
            if (!signal.signal.aborted) wait(false)
            running.current = null
          }
        }}
      >
        <fieldset className="engineering-form" disabled={busy}>
          <legend>
            {address.name} ({unit})
          </legend>
          <EngineeringField label="Location">
            <select
              value={line ? 'line' : 'point'}
              onChange={(event) => setLine(event.target.value === 'line')}
            >
              <option value="point">Point</option>
              <option value="line">Straight line</option>
            </select>
          </EngineeringField>
          {(line ? ['a', 'b'] : ['a']).map((prefix) => (
            <fieldset key={prefix} className="profile-coordinates">
              <legend>{line ? (prefix === 'a' ? 'Start' : 'End') : 'Position'} (m)</legend>
              {['x', 'y', 'z'].map((axis, i) => (
                <label key={axis}>
                  {axis.toUpperCase()}
                  <input
                    name={prefix + axis}
                    type="number"
                    required
                    step="any"
                    inputMode="decimal"
                    defaultValue={prefix === 'a' ? initial[i] : 0}
                  />
                </label>
              ))}
            </fieldset>
          ))}
          {line && (
            <EngineeringField label="Samples">
              <input type="number" name="count" required min="2" max="256" defaultValue="65" />
            </EngineeringField>
          )}
          <button type="submit">{busy ? 'Sampling…' : 'Evaluate location'}</button>
        </fieldset>
      </form>
      {failure && <p role="alert">{failure}</p>}
      {output && sample && (
        <>
          {evaluated && onAnalyze && <button type="button" onClick={() => onAnalyze({
            title: `${address.name} · ${evaluated.end_m ? 'line profile' : 'coordinate probe'}`,
            spec: evaluated,
            report: { kind: 'profile', primary: output },
          })}>Open in Analysis</button>}
          <p>
            {output.method} · {coverage}/{output.samples.length} samples inside the field
          </p>
          {output.samples.length > 1 && (
            <>
              <ProfileChart series={[{ label: address.name, samples: output.samples }]} active={active} select={select} unit={unit} />
              <label>
                Sample{' '}
                <input
                  type="range"
                  min="0"
                  max={output.samples.length - 1}
                  value={active}
                  aria-valuetext={`${describe(sample.distance_m)} m`}
                  onChange={(e) => select(e.target.valueAsNumber)}
                />
              </label>
            </>
          )}
          <output className="profile-value">
            ({sample.xyz_m.map(describe).join(', ')}) m ·{' '}
            {sample.value === null ? 'Outside the field' : describe(sample.value) + ' ' + unit}
          </output>
          {output.elements && <div className="profile-table" tabIndex={0} aria-label="Element values">
            <table>
              <thead><tr><th>Domain</th><th>VTU cell (0-based)</th><th>Element ({unit})</th></tr></thead>
              <tbody>{output.elements.map(el => <tr key={el.cell}>
                <td>{el.domain}</td><td>{el.cell}</td><td>{describe(el.value)}</td>
              </tr>)}</tbody>
            </table>
          </div>}
          {output.samples.length > 1 && (
            <details>
              <summary>Sample table</summary>
              <div className="profile-table" tabIndex={0} aria-label="Profile samples">
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Distance (m)</th>
                      <th scope="col">Value ({unit})</th>
                    </tr>
                  </thead>
                  <tbody>
                    {output.samples.map((row, i) => (
                      <tr key={row.distance_m} aria-current={i === active ? 'true' : undefined}>
                        <th scope="row">
                          <button type="button" onClick={() => select(i)}>
                            {describe(row.distance_m)}
                          </button>
                        </th>
                        <td>{row.value === null ? '—' : describe(row.value)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
          <button type="button" onClick={exportProfile}>
            Export samples (CSV)
          </button>
        </>
      )}
    </details>
  )
}
