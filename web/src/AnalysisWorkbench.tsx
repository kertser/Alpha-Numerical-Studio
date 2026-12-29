import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Download } from 'lucide-react'
import type { AnalysisField, CellAnalysis, ProfileAnalysis } from '../../experiments/p2/contracts'
import { EngineeringField, PropertyFacts } from './EngineeringForm'
import { ReviewDialog } from './Engineering'
import { explain, type Client } from './api'
import { describe, ProfileChart } from './ScientificChart'
import { exportAnalysis, resultTable, type AnalysisReport, type AnalysisSpec, type SavedAnalysis } from './analysisReport'
import './analysis-workbench.css'

export type AnalysisDraft = { spec: AnalysisSpec; title: string; report?: AnalysisReport }
type DraftSpec = ProfileAnalysis | (Omit<CellAnalysis, 'expressions'> & { expressions: string[] })
type Input = Omit<AnalysisDraft, 'spec'> & { spec: DraftSpec; saved?: SavedAnalysis }
type Reference = { source: AnalysisField; requested?: number; case?: { index: number } }
type ChartView = 'values' | 'difference' | 'relative'
const date = new Intl.DateTimeFormat(undefined, { dateStyle: 'short', timeStyle: 'medium' })

function analysisName(spec: DraftSpec) {
  return spec.kind === 'cells' ? 'Cell calculations' : spec.end_m ? 'Line profile' : 'Coordinate probe'
}

function validated(spec: DraftSpec): AnalysisSpec | undefined {
  if (spec.kind === 'profile') return spec
  const [first, ...rest] = spec.expressions
  return first && rest.length < 8 ? { ...spec, expressions: [first, ...rest] } : undefined
}

function sourceTime(entry?: Reference) {
  const stamp = entry?.requested && new Date(entry.requested * 1000)
  return stamp && Number.isFinite(stamp.getTime()) ? date.format(stamp) : undefined
}

function sourceName(source: AnalysisField, entry?: Reference) {
  return [entry?.case && `Case ${entry.case.index + 1}`, `Revision ${source.revision}`, source.run.slice(0, 8)]
    .filter(Boolean).join(' · ')
}

function failureText(reason: unknown) {
  const code = (reason as { error?: string })?.error
  return ({
    'analysis-source-unavailable': 'The saved solution is unavailable. Check its job and archive.',
    'analysis-source-changed': 'The saved source has a different revision or archive. Select the original solution.',
    'analysis-comparison-basis': 'Comparison requires the same quantity, study, frame and physical reference.',
    'analysis-field-unavailable': 'This field is unavailable in the selected archive.',
    'stale-analysis': 'This analysis changed in another window. Reload the saved list.',
    'coincident-profile-endpoints': 'Choose different endpoints for the profile.',
  } as Record<string, string>)[code || ''] || explain(reason)
}

function Position({ name, point, change }: {
  name: string; point: ProfileAnalysis['start_m']; change: (next: ProfileAnalysis['start_m']) => void
}) {
  return (
    <fieldset className="profile-coordinates">
      <legend>{name} (m)</legend>
      {['X', 'Y', 'Z'].map((axis, index) => (
        <label key={axis}>
          {axis}
          <input type="number" step="any" required inputMode="decimal" defaultValue={point[index]}
            name={name + '-' + axis} onChange={(event) => {
              const next: ProfileAnalysis['start_m'] = [...point]
              next[index] = event.target.valueAsNumber
              change(next)
            }} />
        </label>
      ))}
    </fieldset>
  )
}

function Coordinates({ spec, change }: { spec: ProfileAnalysis; change: (next: ProfileAnalysis) => void }) {
  const line = !!spec.end_m
  return (
    <>
      <EngineeringField label="Location">
        <select value={line ? 'line' : 'point'} onChange={(event) => {
          const next = event.target.value === 'line'
          change({ ...spec, end_m: next ? [...spec.start_m] : undefined })
        }}>
          <option value="point">Point</option>
          <option value="line">Straight line</option>
        </select>
      </EngineeringField>
      <Position name={line ? 'Start' : 'Position'} point={spec.start_m} change={(start_m) => change({ ...spec, start_m })} />
      {line && spec.end_m && (
        <>
          <Position name="End" point={spec.end_m} change={(end_m) => change({ ...spec, end_m })} />
          <EngineeringField label="Samples">
            <input type="number" required min={2} max={256} step={1} name="samples" defaultValue={spec.count}
              onChange={(event) => change({ ...spec, count: event.target.valueAsNumber })} />
          </EngineeringField>
        </>
      )}
    </>
  )
}

export function AnalysisWorkbench({ client, incoming }: { client: Client; incoming?: AnalysisDraft }) {
  const [index, list] = useState<SavedAnalysis[]>()
  const [input, setInput] = useState<Input>()
  const [queued, queue] = useState<AnalysisDraft>()
  const [issue, setIssue] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirm, review] = useState(false)
  const [epoch, reset] = useState(0)
  const [generation, reload] = useState(0)
  const [references, setReferences] = useState<Reference[]>()
  const [referenceIssue, setReferenceIssue] = useState('')
  const request = useRef<AbortController>(null)
  const answer = useRef<HTMLDivElement>(null)
  const original = useRef<Input | undefined>(undefined)
  const retry = useRef<{ signature: string; analysis: string; key: string } | undefined>(undefined)
  const current = useRef(input)
  current.current = input
  const changed = !!input && (input.title !== original.current?.title ||
    JSON.stringify(input.spec) !== JSON.stringify(original.current?.spec))
  const field = input?.spec.kind === 'profile' ? input.spec.source : undefined
  const fieldKey = field && JSON.stringify(field)

  function open(draft?: Input) {
    request.current?.abort()
    request.current = null
    retry.current = undefined
    original.current = draft
    setInput(draft)
    reset((value) => value + 1)
    setBusy(false)
    setIssue('')
    setNotice('')
  }

  useEffect(() => {
    if (!incoming) return
    const active = current.current
    if (busy || active && (active.title !== original.current?.title ||
      JSON.stringify(active.spec) !== JSON.stringify(original.current?.spec))) {
      queue(incoming)
      return
    }
    queue(undefined)
    open(incoming)
  }, [incoming])

  useEffect(() => {
    const abort = new AbortController()
    client.query<{ analyses: SavedAnalysis[] }>({ op: 'analyses' }, abort.signal)
      .then((response) => { if (!abort.signal.aborted) list(response.analyses) })
      .catch((error) => { if (!abort.signal.aborted) setIssue(failureText(error)) })
    return () => abort.abort()
  }, [client, generation])

  useEffect(() => {
    setReferences(undefined)
    setReferenceIssue('')
    if (!fieldKey) return
    const abort = new AbortController()
    client.query<{ references: Reference[] }>({ op: 'analysis-references', source: JSON.parse(fieldKey) }, abort.signal)
      .then((response) => { if (!abort.signal.aborted) setReferences(response.references) })
      .catch((error) => { if (!abort.signal.aborted) setReferenceIssue(failureText(error)) })
    return () => abort.abort()
  }, [client, fieldKey])

  useEffect(() => () => request.current?.abort(), [])

  function change(spec: DraftSpec) {
    setInput((draft) => draft && { ...draft, spec, report: undefined })
    setIssue('')
    setNotice('')
  }

  function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input || busy) return
    const spec = validated(input.spec)
    if (!spec) return setIssue('Enter one to eight expressions.')
    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    setIssue('')
    client.query<AnalysisReport>({ op: 'evaluate-analysis', spec }, controller.signal)
      .then((report) => {
        if (!controller.signal.aborted) {
          setInput({ ...input, report })
          requestAnimationFrame(() => answer.current?.querySelector('h3')?.scrollIntoView({ block: 'nearest' }))
        }
      })
      .catch((error) => { if (!controller.signal.aborted) setIssue(failureText(error)) })
      .finally(() => { if (!controller.signal.aborted) setBusy(false) })
  }

  async function write(remove = false) {
    if (!input || busy) return
    const spec = validated(input.spec)
    if (!remove && !spec) return setIssue('Enter one to eight expressions.')
    const previous = input.saved?.version ?? 0
    const signature = JSON.stringify([remove, input.saved?.analysis, previous, input.title, spec])
    if (retry.current?.signature !== signature) {
      retry.current = { signature, analysis: input.saved?.analysis || crypto.randomUUID().replaceAll('-', ''),
        key: crypto.randomUUID().replaceAll('-', '') }
    }
    const { analysis, key } = retry.current
    setBusy(true)
    setIssue('')
    setNotice('')
    try {
      if (remove && input.saved) {
        await client.query({ op: 'remove-analysis', key, analysis, previous })
        open()
        setNotice('Analysis removed.')
      } else if (spec) {
        const saved = await client.query<SavedAnalysis>({ op: 'save-analysis', key, analysis,
          previous, title: input.title, spec })
        const canonical = { ...input, saved, title: saved.title, spec: saved.spec }
        original.current = canonical
        setInput(canonical)
        setNotice('Analysis saved.')
      }
      retry.current = undefined
      reload((value) => value + 1)
    } catch (error) {
      setIssue(failureText(error))
    } finally {
      setBusy(false)
    }
  }

  const lines = input?.spec.kind === 'profile' ? input.spec : undefined
  const expressions = input?.spec.kind === 'cells' ? input.spec.expressions : []
  const report = input?.report
  const exportable = input && validated(input.spec)
  const currentReference = lines?.reference
  const available = currentReference && !references?.some((r) => r.source.run === currentReference.run)
    ? [...(references || []), { source: currentReference }] : references || []
  const referenceEntry = available.find((entry) => entry.source.run === currentReference?.run)
  const referenceTime = sourceTime(referenceEntry)

  return (
    <div className="analysis-workbench">
      <nav className="analysis-index" aria-label="Saved analyses">
        <h3>Saved analyses</h3>
        {index?.length ? index.map((entry) => (
          <button key={entry.analysis} aria-current={entry.analysis === input?.saved?.analysis || undefined}
            disabled={busy} onClick={() => {
              if (changed) setIssue('Save or discard the edits before opening another analysis.')
              else open({ title: entry.title, spec: entry.spec, saved: entry })
            }}>
            <span>{entry.title}</span><small>{analysisName(entry.spec)} · r{entry.spec.source.revision}</small>
          </button>
        )) : <p>{index ? 'Saved queries appear here.' : 'Reading analyses…'}</p>}
        <button type="button" disabled={busy} onClick={() => reload((value) => value + 1)}>Refresh</button>
      </nav>
      <div className="analysis-detail" data-report={!!report && !!exportable}>
        {notice && <p role="status">{notice}</p>}
        {issue && <p role="alert">{issue}</p>}
        {queued && <div className="engineering-actions">
          <p>A new analysis is available. Save the current one to keep its changes.</p>
          <button disabled={busy} onClick={() => { open(queued); queue(undefined) }}>Open new analysis</button>
        </div>}
        {input ? (
          <>
            <form key={epoch} id="analysis-workbench-form" onSubmit={run} autoComplete="off">
              <fieldset className="engineering-form" disabled={busy}>
                <legend>{analysisName(input.spec)}</legend>
                <EngineeringField label="Name" stacked>
                  <input name="title" required maxLength={80} value={input.title}
                    onChange={(event) => setInput({ ...input, title: event.target.value })} />
                </EngineeringField>
                <PropertyFacts rows={[[
                  'Source A', `Revision ${input.spec.source.revision} · Solution ${input.spec.source.run.slice(0, 8)}`,
                ], ...(lines ? [['Quantity', lines.source.field + ' · ' + lines.source.name] as [string, string]] : [])]} />
                {lines ? (
                  <>
                    <Coordinates spec={lines} change={change} />
                    {(available.length > 0 || !references && !referenceIssue) && (
                      <EngineeringField label="Compare with" hint={referenceTime
                        ? `Solution B submitted ${referenceTime}`
                        : 'Both solutions use the same sample locations.'}>
                        <select value={currentReference?.run || ''} disabled={!available.length}
                          onChange={(event) => change({ ...lines,
                            reference: available.find((item) => item.source.run === event.target.value)?.source })}>
                          <option value="">{references || available.length ? 'Select a solution…' : 'Finding compatible solutions…'}</option>
                          {available.map((entry) => <option key={entry.source.run} value={entry.source.run}>
                            {sourceName(entry.source, entry)}
                          </option>)}
                        </select>
                      </EngineeringField>
                    )}
                    {referenceIssue && <small>{referenceIssue}</small>}
                  </>
                ) : (
                  <EngineeringField label="Expressions" hint="One expression per line.">
                    <textarea name="expressions" rows={3} required defaultValue={expressions.join('\n')}
                      spellCheck={false} onChange={(event) => change({ ...input.spec, kind: 'cells',
                        expressions: event.target.value.split('\n').map((line) => line.trim()).filter(Boolean) })} />
                  </EngineeringField>
                )}
                <div className="engineering-actions">
                  <button className="primary" type="submit">{busy ? 'Working…' : 'Evaluate'}</button>
                  <button type="button" disabled={!input.title.trim() || !changed && !!input.saved}
                    onClick={(event) => {
                      if (event.currentTarget.form?.reportValidity()) void write()
                    }}>Save analysis</button>
                  {changed && <button type="button" onClick={() => open(original.current)}>Discard edits</button>}
                  {input.saved && <button type="button" onClick={() => review(true)}>Remove…</button>}
                </div>
              </fieldset>
            </form>
            {report && exportable && (
              <div ref={answer} className="analysis-report">
                <ReportView key={epoch} report={report} exports={(
                  <div className="engineering-actions">
                    {(['csv', 'json', 'html'] as const).map((type) => (
                      <button key={type} onClick={() => exportAnalysis(input.title, exportable, report, type,
                        type === 'html' ? answer.current?.querySelector('canvas')?.toDataURL('image/png') : undefined)}>
                        <Download aria-hidden="true" />{type === 'html' ? 'Export report' : `Export ${type.toUpperCase()}`}
                      </button>
                    ))}
                  </div>
                )} />
              </div>
            )}
          </>
        ) : <p>Open a coordinate probe, line profile or cell calculation from Results to start an analysis.</p>}
      </div>
      {confirm && input?.saved && (
        <ReviewDialog title="Remove saved analysis?" cancel={() => review(false)} actions={(
          <>
            <button onClick={() => review(false)}>Cancel</button>
            <button className="danger" onClick={() => { review(false); void write(true) }}>Remove analysis</button>
          </>
        )}><p>{input.saved.title}</p></ReviewDialog>
      )}
    </div>
  )
}

function ReportView({ report, exports }: { report: AnalysisReport; exports: ReactNode }) {
  const [view, selectView] = useState<ChartView>('values')
  const [active, select] = useState(() => report.kind !== 'profile' ? 0 : Math.max(0,
    report.comparison ? report.comparison.findIndex((sample) => sample.difference !== null)
      : report.primary.samples.findIndex((sample) => sample.value !== null)))
  const [log, scale] = useState(false)
  const table = resultTable(report)
  const first = report.kind === 'profile' ? report.primary : undefined
  const comparison = report.kind === 'profile' ? report.comparison : undefined
  const method = report.kind === 'profile' ? report.comparison_method || report.primary.method : report.cells.method
  const graphUnit = view === 'relative' ? '%' : first?.source.quantity.unit || ''
  const curves = !first ? [] : view !== 'values' && comparison ? [{
    label: view === 'difference' ? 'Difference' : 'Relative change',
    samples: comparison.map((row) => ({ ...row, value: view === 'difference' ? row.difference : row.relative_percent })),
  }] : report.kind === 'profile' && report.reference ? [
    { label: `A · Revision ${first.source.revision}`, samples: first.samples },
    { label: `B · Revision ${report.reference.source.revision}`, samples: report.reference.samples },
  ] : [{ label: 'Value', samples: first.samples }]
  const graphable = !!first && first.samples.length > 1
  const values = curves.flatMap((curve) => curve.samples.flatMap((sample) => sample.value ?? []))
  const canLog = !!values.length && values.every((value) => value > 0)
  const current = Math.min(active, table.rows.length - 1)
  const show = (value: typeof table.rows[number][number]) =>
    typeof value === 'number' ? describe(value) : value ?? '—'
  return (
    <>
      <div className="analysis-report-header">
        <h3>Result</h3>
        {exports}
      </div>
      <p>{method}</p>
      {report.kind === 'profile' && comparison && <p>Shared coverage {report.coverage}/{comparison.length} samples</p>}
      {graphable && first && (
        <>
          <div className="analysis-chart-tools">
            {comparison && <label>Chart
              <select value={view} onChange={(event) => selectView(event.target.value as ChartView)}>
                <option value="values">A and B</option>
                <option value="difference">B − A</option>
                <option value="relative">Relative change</option>
              </select>
            </label>}
            <label><input type="checkbox" checked={log && canLog} disabled={!canLog}
              onChange={(event) => scale(event.target.checked)} /> Logarithmic scale</label>
          </div>
          <ProfileChart series={curves} active={current} select={select} unit={graphUnit} logarithmic={log && canLog} />
          <label className="analysis-cursor">Sample
            <input type="range" min={0} max={first.samples.length - 1} value={current}
              aria-valuetext={`${describe(first.samples[current].distance_m)} m`}
              onChange={(event) => select(event.target.valueAsNumber)} />
          </label>
          <output aria-live="polite">
            {describe(first.samples[current].distance_m)} m · {curves.map((curve) => {
              const value = curve.samples[current].value
              return `${curve.label} ${value === null ? 'no value' : `${describe(value)} ${graphUnit}`}`
            }).join(' · ')}
          </output>
        </>
      )}
      <div className="analysis-table" tabIndex={0} aria-label="Numerical result table">
        <table>
          <thead><tr>{table.headings.map((heading) => <th key={heading} scope="col">{heading}</th>)}</tr></thead>
          <tbody>
            {table.rows.map((row, index) => (
              <tr key={index} aria-current={graphable && index === current ? 'true' : undefined}>
                <th scope="row">{graphable ? <button type="button" onClick={() => select(index)}>{show(row[0])}</button> : show(row[0])}</th>
                {row.slice(1).map((value, column) => <td key={column}>{show(value)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
