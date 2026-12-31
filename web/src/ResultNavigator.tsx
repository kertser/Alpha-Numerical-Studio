import { useEffect, useState } from 'react'
import { ChartLine, ChartColumn, CircleDot, Database, FileText, Focus, Grid2x2, ListTree, MapPin, MoveUpRight, Sigma, Table2 } from 'lucide-react'
import { explain, type Client, type Row } from './api'
import { readMeasures, type Dataset } from './Dataset'
import type { FieldSource, NodeLocation } from './scene'
import type { AnalysisDraft } from './AnalysisWorkbench'
import type { SavedAnalysis } from './analysisReport'
import { displayUnit, fieldLabel, matchesField } from './fieldCatalogue'
import { profileLocation } from './profileLocation'
import type { ResultView } from './resultView'
import { SavedPlotList } from './SavedPlotList'
import './result-navigator.css'

type Props = {
  client: Client
  rows: Row[]
  run: string
  select: (id: string) => void
  data?: Dataset
  artifact?: string
  plotted?: Pick<NonNullable<FieldSource['evaluation']>, 'field' | 'name' | 'checksum'>
  history?: 'time' | 'frequency'
  plot: (source: FieldSource, location?: NodeLocation) => void
  analyze: (draft?: AnalysisDraft) => void
  links: [string, string][]
  refresh?: string
  plotVersion: number
  openSavedPlot: (view: ResultView) => void
  focusTools?: () => void
}

type NativeField = NonNullable<Dataset['fields']>[number]
type Measures = Awaited<ReturnType<typeof readMeasures>>

function FieldActions({ client, run, artifact, revision, field, plotted, history, plot, analyze }:
  Pick<Props, 'client' | 'run' | 'plotted' | 'history' | 'plot' | 'analyze'> &
  { field: NativeField; artifact: string; revision: number }) {
  const [result, setResult] = useState<Measures>()
  const [issue, fail] = useState('')
  const [selected, choose] = useState('')
  useEffect(() => {
    const request = new AbortController()
    readMeasures({ client, run, artifact, revision }, field, request.signal).then(data => {
      if (!request.signal.aborted) setResult(data)
    }).catch(error => {
      if (!request.signal.aborted) fail(explain(error))
    })
    return () => request.abort()
  }, [client, run, artifact, revision, field.hash, field.frame, field.name, field.mesh])
  if (!result) return issue ? <p role="alert">{issue}</p> : <small role="status">Reading quantities…</small>
  const visible = plotted?.field === field.name && plotted.checksum === field.hash ? plotted.name : ''
  const name = [selected, visible].find(key => result.quantities.includes(key)) ?? result.quantities[0]
  const reading = result.statistics[name]
  const verified = reading?.source
  if (!verified || verified.run !== run || verified.artifact !== artifact || verified.revision !== revision ||
      verified.mesh_hash !== field.mesh || verified.evaluation?.checksum !== field.hash ||
      verified.evaluation.field !== field.name || verified.evaluation.name !== name ||
      verified.quantity.frame !== field.frame) return <p role="alert">Quantity unavailable on this frame.</p>
  const source = { run, revision, artifact, field: field.name, mesh: field.mesh, checksum: field.hash,
    frame: field.axes ? field.frame : undefined, name, derived: reading.derived }
  const title = fieldLabel(field.name) + (name === field.name ? '' : ' · ' + name)
  const scope = result.integration
  const line = result.bounds_m && profileLocation(result.bounds_m, 'line')
  const arc = result.bounds_m && profileLocation(result.bounds_m, 'arc')
  const point = result.bounds_m && result.bounds_m[0].map((value,i) => (value + result.bounds_m![1][i])/2)
  return <>
    {result.quantities.length > 1 && <select aria-label="Result component" value={name} onChange={e => choose(e.target.value)}>
      {result.quantities.map(key => <option key={key}>{key}</option>)}
    </select>}
    <details open>
      <summary>Plots</summary>
      <button onClick={() => plot(verified)}><Grid2x2 />Plot quantity</button>
      {line && <button onClick={() => analyze({ title: title + ' · Line', spec: { kind: 'profile', source, ...line } })}>
        <MoveUpRight />Line profile</button>}
      {arc && <button onClick={() => analyze({ title: title + ' · Arc', spec: { kind: 'profile', source, ...arc } })}>
        <CircleDot />Circular profile</button>}
      <button onClick={() => analyze({ title: title + ' · Distribution',
        spec: { kind: 'distribution', source, bins: 16, unit: field.unit } })}><ChartColumn />Nodal distribution</button>
    </details>
    {scope && <details open>
      <summary>Derived values</summary>
      {(['domain','boundary'] as const).map(level => scope[level].length > 0 &&
        <button key={level} onClick={() => analyze({ title: title + ' · ' + level + ' integral', scope,
          spec: { kind: 'integral', level, source, entities: [], revolved: scope.axisymmetric } })}>
          <Sigma />{level === 'domain' ? 'Domain' : 'Boundary'} integral</button>)}
    </details>}
    <details open>
      <summary>Probes &amp; monitors</summary>
      {point && <button onClick={() => analyze({ title: title + ' · Point', spec: { kind: 'profile', source, start_m: point as [number,number,number] } })}>
        <MapPin />Point value</button>}
      {history && <button onClick={() => analyze({ title: title + ' · History',
        spec: { kind: 'profile', source, history_axis: history, start_m: reading.maximum.xyz_m as [number,number,number] } })}>
        <ChartLine />{history === 'time' ? 'Time history' : 'Frequency response'}</button>}
      {(['minimum','maximum'] as const).map(end => <button key={end} onClick={() => plot(verified, { ...reading[end], end })}>
        <Focus />Show {end}</button>)}
    </details>
  </>
}

export function ResultNavigator(props: Props) {
  const { rows, run, select, data, client, plotted, artifact, links, analyze, refresh } = props
  const [filter, search] = useState('')
  const [chosen, choose] = useState('')
  useEffect(() => {
    if (plotted?.field) {
      search('')
      choose(plotted.field)
    }
  }, [run, plotted?.field, plotted?.name])
  const [saved, list] = useState<SavedAnalysis[]>([])
  const [issue, fail] = useState('')
  useEffect(() => {
    const request = new AbortController()
    client.query<{ analyses: SavedAnalysis[] }>({ op: 'analyses' }, request.signal).then(result => {
      if (!request.signal.aborted) { list(result.analyses); fail('') }
    }).catch(error => { if (!request.signal.aborted) fail(explain(error)) })
    return () => request.abort()
  }, [client, refresh])
  const row = rows.find(r => r.run === run)
  const fields = data?.fields?.filter(f => f.association === 'point' && matchesField(filter, f, 'Nodes')) ?? []
  const active = fields.find(f => f.name === chosen) ?? fields.find(f => f.name === plotted?.field) ?? fields[0]
  return <nav className="result-navigator" aria-label="Result explorer">
    <h3><Database />Datasets</h3>
    {row ? <select aria-label="Active solution" value={run} onChange={e => {
      search(''); choose(''); select(e.target.value)
    }}>
      {rows.map((r,i) => <option key={r.run} value={r.run}>
        {r.sweep ? 'Case ' + (r.sweep.index+1) : r.op === 'dose' ? 'Exposure' :
          r.operation === 'trace-rays' ? 'Ray trace' : 'Solution'} · r{r.rev} · #{rows.length-i}
      </option>)}
    </select> : <small>Complete a study to add results.</small>}
    <SavedPlotList client={client} refresh={props.plotVersion} open={props.openSavedPlot} />
    {row && data?.fields?.some(f => f.association === 'point') && artifact && <>
      <input type="search" aria-label="Filter result fields" placeholder="Field, symbol or unit" value={filter}
        onChange={e => search(e.target.value)} />
      {active ? <>
        <select aria-label="Result field" value={active.name} onChange={e => choose(e.target.value)}>
          {fields.map(f => <option key={f.name} value={f.name}>{fieldLabel(f.name)} · {displayUnit(f.unit)}</option>)}
        </select>
        <FieldActions key={[run,artifact,active.name,active.hash,active.frame].join('/')}
          {...props} field={active} artifact={artifact} revision={row.rev} />
      </> : <small>No matching fields.</small>}
    </>}
    <details open>
      <summary>Tables &amp; comparisons</summary>
      <button onClick={() => analyze()}><ListTree />Engineering Analysis</button>
      {issue && <small role="alert">{issue}</small>}
      {saved.map(item => <button key={item.analysis} onClick={() => analyze({ spec: item.spec, title: item.title, saved: item })}>
        {item.spec.kind === 'profile' && item.spec.reference ? <ChartLine /> : <Table2 />}
        <span>{item.title} · r{item.spec.source.revision}</span></button>)}
    </details>
    {links.length > 0 && <details open>
      <summary>Dataset tools</summary>
      {links.map(([id, label]) => <button key={id} onClick={() => {
        props.focusTools?.()
        requestAnimationFrame(() => {
          const node = document.getElementById(id)
          node?.focus({preventScroll:true})
          node?.scrollIntoView({block:'start'})
        })
      }}><FileText />{label}</button>)}
    </details>}
  </nav>
}
