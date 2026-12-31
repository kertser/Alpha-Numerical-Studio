import { useEffect, useRef, useState } from 'react'
import { Grid2x2 } from 'lucide-react'
import { explain, type Client } from './api'
import { readSavedPlot, type SavedPlot } from './savedPlots'
import type { ResultView } from './resultView'
import { fieldLabel } from './fieldCatalogue'

export function SavedPlotList({ client, refresh, open }: {
  client: Client; refresh: number; open: (view: ResultView) => void
}) {
  const [plots, show] = useState<SavedPlot[]>([])
  const [before, page] = useState<number | null>()
  const [issue, fail] = useState('')
  const [busy, wait] = useState(true)
  const request = useRef<AbortController | null>(null)
  useEffect(() => () => request.current?.abort(), [])

  async function read(cursor?: number) {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    wait(true)
    fail('')
    try {
      const next = await client.query<{ plots: SavedPlot[]; before?: number | null }>({
        op: 'project-plots', before: cursor,
      }, controller.signal)
      if (!controller.signal.aborted) {
        show(current => cursor ? [...current, ...next.plots] : next.plots)
        page(next.before ?? null)
      }
    } catch (error) {
      if (!controller.signal.aborted) fail(explain(error))
    } finally {
      if (!controller.signal.aborted) wait(false)
    }
  }
  useEffect(() => { void read() }, [client, refresh])

  async function select(plot: SavedPlot) {
    request.current?.abort()
    const controller = new AbortController()
    request.current = controller
    wait(true)
    fail('')
    try {
      const view = await readSavedPlot(client, plot, controller.signal)
      if (!controller.signal.aborted) open(view)
    } catch (error) {
      if (!controller.signal.aborted) fail(explain(error))
    } finally {
      if (!controller.signal.aborted) wait(false)
    }
  }

  return <details open>
    <summary>Saved plots</summary>
    {issue && <small role="alert">{issue}</small>}
    {!!plots.length && <div className="saved-plot-list" role="group" aria-label="Project views">
      {plots.map(plot => <button type="button" className="saved-plot-entry" key={plot.plot + '/' + plot.version}
        disabled={busy} onClick={() => select(plot)}>
        <Grid2x2 />
        <span>
          <span>{plot.title || (plot.name === plot.field ? fieldLabel(plot.field) : plot.name)}</span>
          <small>{plot.representation} · r{plot.revision} · v{plot.version}</small>
        </span>
      </button>)}
    </div>}
    {!plots.length && !issue && <small role={busy ? 'status' : undefined}>
      {busy ? 'Reading project plots…' : 'Save a view from Plot settings.'}
    </small>}
    {issue && <button type="button" disabled={busy} onClick={() => read()}>Reload plots</button>}
    {before != null && <button type="button" disabled={busy} onClick={() => read(before)}>Older plots</button>}
  </details>
}
