import { useEffect, useId, useRef, useState } from 'react'
import { ArrowDown, ArrowUp, X } from 'lucide-react'
import { EngineeringDialog, EngineeringField, PropertySection } from './EngineeringForm'
import { explain, type Client } from './api'
import { exportProjectReport, type AnalysisFigure, type AnalysisReport, type AnalysisSpec, type SavedAnalysis } from './analysisReport'
import { readSavedPlot, savedPlotTitle, type SavedPlot } from './savedPlots'
import { captureReportPlot } from './ReportPlotFigure'
import { fieldTitle } from './scene'

type Section = Pick<SavedAnalysis, 'analysis' | 'version' | 'title' | 'spec'> | SavedPlot
type PlotPage = { plots: SavedPlot[]; before?: number | null }
type ReportInfo = { report: string; title: string; version: number; modified: number }
type SavedReport = ReportInfo & { sections: Section[] }
type ReportIndex = ReportInfo & { count: number }

const sectionKey = (section: Section) => ('plot' in section ? 'plot/' + section.plot : 'analysis/' + section.analysis) + '/' + section.version
const sectionTitle = (section: Section) => 'plot' in section ? savedPlotTitle(section) : section.title

function pngData(image: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(image)
  })
}

export function ProjectReports({ client, analyses, close, capture }: {
  client: Client; analyses: SavedAnalysis[]; close: () => void
  capture: (spec: AnalysisSpec, report: AnalysisReport, signal: AbortSignal) => Promise<AnalysisFigure[]>
}) {
  const titleId = useId()
  const dialog = useRef<HTMLDialogElement>(null)
  const request = useRef<AbortController | null>(null)
  const [catalogue, setCatalogue] = useState(analyses)
  const [plots, setPlots] = useState<SavedPlot[]>([])
  const [beforePlot, setBeforePlot] = useState<number | null>()
  const [index, setIndex] = useState<ReportIndex[]>()
  const [saved, setSaved] = useState<SavedReport>()
  const [title, editTitle] = useState('')
  const [sections, editSections] = useState<Section[]>([])
  const [operation, setOperation] = useState('')
  const [includeData, setIncludeData] = useState(false)
  const [problem, setProblem] = useState('')
  const [status, setStatus] = useState('')
  const [confirm, setConfirm] = useState<'close' | 'remove'>()
  const dirty = title !== (saved?.title ?? '') ||
    sections.map(sectionKey).join(',') !== (saved?.sections ?? []).map(sectionKey).join(',')
  const available = catalogue.filter(item => !sections.some(section => sectionKey(section) === sectionKey(item)))
  const availablePlots = plots.filter(item => !sections.some(section => sectionKey(section) === sectionKey(item)))

  function reset(report?: SavedReport) {
    setSaved(report)
    editTitle(report?.title ?? '')
    editSections(report?.sections ?? [])
    setConfirm(undefined)
  }

  async function run(label: string, action: (signal: AbortSignal) => Promise<void>) {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    setOperation(label)
    setProblem('')
    setStatus('')
    try {
      await action(controller.signal)
    } catch (e) {
      if (!controller.signal.aborted) setProblem(explain(e))
    } finally {
      if (!controller.signal.aborted) setOperation('')
    }
  }

  function refresh() {
    return run('Reading project reports', async signal => {
      const [answer, sources, page] = await Promise.all([
        client.query<{ reports: ReportIndex[] }>({op:'project-reports'}, signal),
        client.query<{ analyses: SavedAnalysis[] }>({op:'analyses'}, signal),
        client.query<PlotPage>({op:'project-plots'}, signal),
      ])
      if (!signal.aborted) {
        setIndex(answer.reports)
        setCatalogue(sources.analyses)
        setPlots(page.plots)
        setBeforePlot(page.before ?? null)
      }
    })
  }

  function olderPlots() {
    if (beforePlot == null) return
    void run('Reading saved plots', async signal => {
      const page = await client.query<PlotPage>({ op:'project-plots', before:beforePlot }, signal)
      if (!signal.aborted) {
        setPlots(current => [...current, ...page.plots])
        setBeforePlot(page.before ?? null)
      }
    })
  }

  useEffect(() => {
    dialog.current?.showModal()
    void refresh()
    return () => request.current?.abort()
  }, [client])

  function open(report: string) {
    if (dirty) {
      setProblem('Save the changes or discard them before opening another report.')
      return
    }
    if (!report) {
      reset()
      return
    }
    void run('Opening report', async signal => {
      const answer = await client.query<SavedReport>({ op:'project-reports', report }, signal)
      if (!signal.aborted) reset(answer)
    })
  }

  function save() {
    const [first, ...rest] = sections.map(section => 'plot' in section
      ? { plot:section.plot, version:section.version } : { analysis:section.analysis, version:section.version })
    if (!first) return
    void run('Saving report', async signal => {
      const answer = await client.query<SavedReport>({
        op:'save-project-report', key:crypto.randomUUID().replaceAll('-', ''),
        report:saved?.report ?? crypto.randomUUID().replaceAll('-', ''), previous:saved?.version ?? 0,
        title, sections:[first, ...rest],
      }, signal)
      if (signal.aborted) return
      reset(answer)
      setIndex(old => [{ report:answer.report, title:answer.title, version:answer.version,
        modified:answer.modified, count:answer.sections.length }, ...(old ?? []).filter(row => row.report !== answer.report)])
      setStatus('Saved report version ' + answer.version + '.')
    })
  }

  function remove() {
    if (!saved) return
    void run('Removing report', async signal => {
      await client.query({ op:'remove-project-report', key:crypto.randomUUID().replaceAll('-', ''),
        report:saved.report, previous:saved.version }, signal)
      if (signal.aborted) return
      setIndex(old => old?.filter(item => item.report !== saved.report))
      reset()
      setStatus('Report removed.')
    })
  }

  function exportHtml() {
    void run('Evaluating report sections', async signal => {
      const entries: Parameters<typeof exportProjectReport>[2] = []
      let missing = 0
      let missingFigures = 0
      for (const [index, section] of sections.entries()) {
        setOperation(`Preparing section ${index + 1} of ${sections.length}`)
        if ('plot' in section) {
          const title = savedPlotTitle(section)
          let source
          let annotation
          try {
            const view = await readSavedPlot(client, section, signal)
            source = view.layer.source ?? undefined
            annotation = view.annotation
            const image = await pngData(await captureReportPlot(client, view, signal))
            entries.push({ ...section, title, image, source, annotation })
          } catch (e) {
            if (signal.aborted) return
            missingFigures++
            entries.push({ ...section, title, source, annotation, issue:explain(e) })
          }
          continue
        }
        let result: AnalysisReport
        try {
          result = await client.query<AnalysisReport>({ op:'evaluate-analysis', spec:section.spec }, signal)
        } catch (e) {
          if (signal.aborted) return
          missing++
          entries.push({ ...section, issue:explain(e) })
          continue
        }
        let graphics: AnalysisFigure[] = []
        let graphicsUnavailable = false
        try {
          if (result.kind === 'temporal-field') {
            const source = result.source
            const { project, revision, run, artifact } = source
            const png = await pngData(await captureReportPlot(client, { layer: { project, revision, run, artifact, source } }, signal))
            graphics = [{ png, label: fieldTitle(source), legend: [] }]
          } else graphics = await capture(section.spec, result, signal)
        } catch {
          if (signal.aborted) return
          missingFigures++
          graphicsUnavailable = true
        }
        entries.push({ ...section, result, graphics, graphicsUnavailable })
      }
      if (signal.aborted) return
      exportProjectReport(title.trim(), dirty ? undefined : saved?.version, entries, includeData)
      const sectionsStatus = missing ? `${missing} unavailable ${missing === 1 ? 'section' : 'sections'}` : ''
      const figuresStatus = missingFigures ? `graphics unavailable in ${missingFigures} ${missingFigures === 1 ? 'section' : 'sections'}` : ''
      const issues = [sectionsStatus, figuresStatus].filter(Boolean)
      setStatus(issues.length ? 'Report exported with ' + issues.join(' and ') + '.' : 'Report exported.')
    })
  }

  function dismiss() {
    if (dirty) setConfirm('close')
    else close()
  }

  function move(i: number, direction: number) {
    const next = sections.slice()
    const entry = next.splice(i,1)[0]
    next.splice(i+direction, 0, entry)
    editSections(next)
  }

  const ready = !!(title.trim() && sections.length)
  return <EngineeringDialog ref={dialog} aria-labelledby={titleId} className="project-report-dialog"
    onCancel={event => { event.preventDefault(); dismiss() }}>
    <header className="property-header">
      <h2 id={titleId}>Project reports</h2>
      <button type="button" aria-label="Close Project reports" onClick={dismiss}><X /></button>
    </header>
    {problem && <p role="alert">{problem}</p>}
    {(operation || status) && <p role="status">{operation || status}</p>}
    <fieldset disabled={!!operation || !!confirm} className="engineering-form">
      <EngineeringField label="Report" stacked>
        <select value={saved?.report ?? ''} onChange={e => open(e.target.value)}>
          <option value="">New report</option>
          {index?.map(row => <option key={row.report} value={row.report}>
            {row.title} · v{row.version} · {row.count} {row.count === 1 ? 'section' : 'sections'}
          </option>)}
        </select>
      </EngineeringField>
      <EngineeringField label="Title" stacked>
        <input value={title} maxLength={80} required onChange={e => editTitle(e.target.value)} />
      </EngineeringField>
      <PropertySection title="Sections">
        {sections.length > 0 && <ol className="project-report-sections">
          {sections.map((section, i) => <li key={sectionKey(section)}>
            <div><b>{sectionTitle(section)}</b><small>{'plot' in section
              ? section.representation + ' v' + section.version + ' · Solution r' + section.revision
              : 'Analysis v' + section.version + ' · Solution r' + section.spec.source.revision}</small></div>
            <button type="button" aria-label={'Move ' + sectionTitle(section) + ' up'} disabled={!i}
              onClick={() => move(i, -1)}><ArrowUp /></button>
            <button type="button" aria-label={'Move ' + sectionTitle(section) + ' down'} disabled={i+1 === sections.length}
              onClick={() => move(i, 1)}><ArrowDown /></button>
            <button type="button" aria-label={'Remove ' + sectionTitle(section) + ' from report'}
              onClick={() => editSections(sections.filter((_, n) => n !== i))}><X /></button>
          </li>)}
        </ol>}
        <EngineeringField label="Add saved analysis">
          <select value="" disabled={!available.length || sections.length === 12} onChange={e => {
            const item = available.find(entry => sectionKey(entry) === e.target.value)
            if (item) editSections([...sections, item])
          }}>
            <option value="">{sections.length === 12 ? '12 sections selected' :
              available.length ? 'Select analysis' : 'No other saved analyses'}</option>
            {available.map(item => <option key={sectionKey(item)} value={sectionKey(item)}>
              {item.title} · v{item.version} · r{item.spec.source.revision}
            </option>)}
          </select>
        </EngineeringField>
        {(plots.length > 0 || beforePlot != null) && <EngineeringField label="Add saved plot">
          <select value="" disabled={!availablePlots.length || sections.length === 12} onChange={event => {
            const item = availablePlots.find(plot => sectionKey(plot) === event.target.value)
            if (item) editSections([...sections, item])
          }}>
            <option value="">{sections.length === 12 ? '12 sections selected' :
              availablePlots.length ? 'Select plot' : 'No other saved plots'}</option>
            {availablePlots.map(plot => <option key={sectionKey(plot)} value={sectionKey(plot)}>
              {savedPlotTitle(plot)} · v{plot.version} · r{plot.revision}
            </option>)}
          </select>
        </EngineeringField>}
        {beforePlot != null && <button type="button" onClick={olderPlots}>Older plots</button>}
      </PropertySection>
      {sections.some(section => 'analysis' in section) && <label>
        <input type="checkbox" checked={includeData} onChange={event => setIncludeData(event.target.checked)} />
        Include analysis CSV and JSON
      </label>}
    </fieldset>
    <div className="engineering-actions">
      {confirm ? <>
        <span>{confirm === 'close' ? 'Discard unsaved edits?' : 'Remove this project report?'}</span>
        <button type="button" disabled={!!operation} onClick={() => setConfirm(undefined)}>Keep editing</button>
        <button type="button" className="danger" disabled={!!operation} onClick={confirm === 'close' ? close : remove}>
          {confirm === 'close' ? 'Discard and close' : 'Remove report'}
        </button>
      </> : <>
        <button type="button" className="primary" disabled={!ready || !!operation || !dirty} onClick={save}>Save report</button>
        <button type="button" disabled={!ready || !!operation} onClick={exportHtml}>Export HTML</button>
        {dirty && <button type="button" disabled={!!operation} onClick={() => reset(saved)}>Discard edits</button>}
        {saved && <button type="button" disabled={!!operation} onClick={() => setConfirm('remove')}>Remove…</button>}
        <button type="button" disabled={!!operation} onClick={() => void refresh()}>Refresh list</button>
      </>}
    </div>
  </EngineeringDialog>
}
