import { useEffect, useState } from 'react'
import { type Client, download, explain } from './api'
import { describe, XYChart } from './ScientificChart'
import { EngineeringField, PropertySection } from './EngineeringForm'
import { key, slices, sweepCSV, type Measure, type ResponseData, type SweepView } from './sweepData'
import type { FieldSource } from './scene'
import { chartScale, displayUnit } from './fieldCatalogue'
import { SweepProbe } from './SweepProbe'

export function SweepResponse({ client, revision, study, run, frame, snapshot, saved, save, select }: {
  client: Client; revision: number; study: string; run: string; snapshot: string
  frame?: number; saved?: SweepView; save: (view: SweepView) => void; select: (run: string, source?: FieldSource) => void
}) {
  const view: SweepView = saved?.revision === revision && saved.study === study ? saved : { revision, study, open: false }
  const [data, load] = useState<ResponseData>()
  const [error, fail] = useState('')
  const [busy, wait] = useState(false)
  const [retry, refresh] = useState(0)
  useEffect(() => {
    if (!view.open) return
    const request = new AbortController()
    fail('')
    wait(true)
    client.query<ResponseData>({ op: 'sweep-response', revision, study, time_s: view.time_s,
      frequency_Hz: view.frequency_Hz, probe: view.probe }, request.signal)
      .then(result => { if (!request.signal.aborted) load(result) })
      .catch(e => { if (!request.signal.aborted) fail(explain(e)) })
      .finally(() => { if (!request.signal.aborted) wait(false) })
    return () => request.abort()
  }, [view.open, view.time_s, view.frequency_Hz, view.probe, client, revision, study, retry, snapshot])
  const metrics = new Map<string, Pick<Measure, 'name' | 'unit'>>(
    data?.points.flatMap(p => p.measures.map(m => [key(m), m] as const)))
  if (data?.probe_measure) metrics.set(key(data.probe_measure), data.probe_measure)
  const measure = (view.metric && metrics.get(view.metric)) || data?.probe_measure || metrics.values().next().value
  const probeSelected = !!measure && !!data?.probe_measure && key(measure) === key(data.probe_measure)
  const axis = data?.axes.find(a => a.name === view.axis) ?? (view.axis === '' ? undefined : data?.axes[0])
  const groups = data && measure ? slices(data, axis?.name ?? '', key(measure)) : []
  const index = view.index ?? data?.points.find(p => p.run === run)?.index
  const group = groups.find(g => g.rows.some(r => r.point.index === index)) ?? groups[0]
  const rows = group?.rows ?? []
  const active = Math.max(0, rows.findIndex(r => r.point.index === index))
  const selected = rows[active]
  const choose = (i: number) => save({ ...view, index: rows[i].point.index })
  const sampled = groups.flatMap(item => item.rows)
  const [parameterUnit, parameterScale] = chartScale(axis?.unit ?? '#', Math.max(0, ...sampled.map(item => Math.abs(item.coordinate))))
  const [valueUnit, valueScale] = chartScale(measure?.unit ?? '', Math.max(0, ...sampled.map(item => Math.abs(item.value))))
  const [timeUnit, timeScale] = chartScale('s', data?.coordinates_s?.at(-1) ?? 0)
  const [frequencyUnit, frequencyScale] = (data?.frequencies_Hz?.at(-1) ?? 0) >= 1000 ? ['kHz', .001] as const : ['Hz', 1] as const
  const comparisonKind = data?.frequencies_Hz ? 'frequency' : data?.coordinates_s ? 'time' : undefined
  function exportCases() {
    if (data && measure) download(new Blob([sweepCSV(data, view, measure, client.project)], { type: 'text/csv' }),
      'sweep-r' + revision + '.csv')
  }
  return <PropertySection title="Parametric response">
    <button aria-expanded={view.open} onClick={() => save({ ...view, open: !view.open })}>
      {view.open ? 'Hide response' : 'Compare sweep cases'}
    </button>
    {view.open && (error ? <p role="alert">{error} {view.probe &&
      <button onClick={() => save({...view, probe: undefined, metric: undefined})}>Clear point</button>} {view.time_s != null || view.frequency_Hz != null
      ? <button onClick={() => save({ ...view, time_s: undefined, frequency_Hz: undefined })}>Use available output</button>
      : <button onClick={() => refresh(retry+1)}>Retry</button>}</p>
      : !data ? <p role="status">Checking archived solutions…</p>
      : <>
        <p>Revision {revision} · {data.mode === 'paired' ? 'Paired parameters' : 'Cartesian product'} · Latest attempt per case</p>
        {!!data.coordinates_s?.length && <EngineeringField label="Comparison time" stacked
          hint="Use original outputs at the same physical time in every case.">
          <select value={view.time_s ?? data.time_s ?? ''} onChange={e => save({ ...view, time_s: Number(e.target.value) })}>
            {data.coordinates_s.map(t => <option key={t} value={t}>{describe(t*timeScale)} {timeUnit}</option>)}
          </select>
        </EngineeringField>}
        {!!data.frequencies_Hz?.length && <EngineeringField label="Comparison frequency" stacked
          hint="Use original outputs at the same physical frequency in every case.">
          <select value={view.frequency_Hz ?? data.frequency_Hz ?? ''} onChange={e => save({ ...view, frequency_Hz: Number(e.target.value) })}>
            {data.frequencies_Hz.map(f => <option key={f} value={f}>{describe(f*frequencyScale)} {frequencyUnit}</option>)}
          </select>
        </EngineeringField>}
        {busy && <p role="status">Updating archived response…</p>}
        {!!data.probe_fields?.length && <SweepProbe key={JSON.stringify([revision, study])}
          fields={data.probe_fields} applied={view.probe} busy={busy}
          savedUnit={view.probe_unit} rememberUnit={probe_unit => save({...view, probe_unit})}
          apply={probe => save({...view, probe, metric: undefined})} />}
        {measure && selected ? <>
          <div className="engineering-form">
            <EngineeringField label="Response" stacked>
              <select value={key(measure)} onChange={e => save({ ...view, metric: e.target.value })}>
                {[...metrics.values()].map(m => <option key={key(m)} value={key(m)}>{m.name} ({displayUnit(m.unit)})</option>)}
              </select>
            </EngineeringField>
            <EngineeringField label="Horizontal axis" stacked>
              <select value={axis?.name ?? ''} onChange={e => save({ ...view, axis: e.target.value })}>
                {data.axes.map(a => <option key={a.name} value={a.name}>{a.name} ({displayUnit(a.unit)})</option>)}
                <option value="">Case number</option>
              </select>
            </EngineeringField>
            {group.label && <EngineeringField label="Fixed parameters" stacked>
              <select value={group.label} onChange={e => save({ ...view, index: groups.find(g => g.label === e.target.value)!.rows[0].point.index })}>
                {groups.map(g => <option key={g.label}>{g.label}</option>)}
              </select>
            </EngineeringField>}
          </div>
          {group.repeated ? <p>Several cases share an axis value. <button onClick={() => save({ ...view, axis: '' })}>Plot by case number</button></p> :
            rows.length > 1 ?
            <XYChart key={JSON.stringify([axis,group.label,key(measure)])} label="Sweep response"
              series={[{ label: measure.name, samples: rows.map(row => ({
                coordinate: row.coordinate*parameterScale, value: row.value*valueScale,
              })) }]} active={active} select={choose} logarithmic={false}
              markSamples separateMarkers unit={valueUnit} argument={axis?.name ?? 'Case'} argumentUnit={parameterUnit} />
              : <p>Only one archived value in this selection.</p>}
          <output className="profile-value">
            Case {selected.point.index+1} · {Object.entries(selected.point.parameters).map(([k,v]) => k + ' = ' + v).join(' · ')}
            {' → '}{describe(selected.value*valueScale)} {valueUnit}
          </output>
          <div className="row wrap">
            {measure.name.endsWith(' · Domain mean') && <small>{selected.point.method}</small>}
            {rows.some(row => row.point.status === 'unknown') && <small>Solver convergence is unverified for some archived values.</small>}
          </div>
          <div className="row">
            <button disabled={busy || selected.point.run === run && (!selected.point.source || selected.point.source.quantity.frame === frame)}
              onClick={() => select(selected.point.run!, selected.point.source)}>Open case {selected.point.index+1}</button>
            <button disabled={busy} onClick={exportCases}>Export all cases CSV</button>
          </div>
        </> : <>
          <p>{probeSelected ? 'No cases have a value at this point.' : 'No measurements available at this output.'}</p>
          {probeSelected && <button disabled={busy} onClick={exportCases}>Export all cases CSV</button>}
        </>}
        <details>
          <summary>All cases · {sampled.length} of {data.points.length} with values</summary>
          <ol className="response-cases">
            {data.points.map(p => {
              const m = measure && p.measures.find(m => key(m) === key(measure))
              return <li key={p.index}>
                {Object.entries(p.parameters).map(([k,v]) => k + ' = ' + v).join(' · ')}
                {m ? <button disabled={busy} onClick={() => save({ ...view, index:p.index })}>{describe(m.value*valueScale)} {valueUnit}</button> :
                  <small>{probeSelected && p.probe_issue === 'outside-mesh' ? 'Point outside this mesh' :
                    probeSelected && p.probe_issue === 'field-unavailable' ? 'Probe field unavailable' :
                    p.status === 'converged' || p.status === 'unknown' && comparisonKind
                      ? !p.source && comparisonKind ? 'No saved output at this ' + comparisonKind : 'Quantity unavailable'
                      : p.status}</small>}
              </li>
            })}
          </ol>
        </details>
      </>)}
  </PropertySection>
}
