import { useState, useEffect, useMemo } from 'react'
import type { PlotDisplay } from '../../experiments/p2/contracts'
import { type Client, explain } from './api'
import type { Camera, Evaluation, Layer, Style } from './scene'
import { validContourLevels, validIntervals } from './isolines'
import type { Scale } from './cutView'
import type { ResultView } from './resultView'
import { readSavedPlot } from './savedPlots'

type Entry = { version: number; display: PlotDisplay }
function xyz([x, y, z]: number[]): [number, number, number] {
  return [x, y, z]
}

export function ProjectPlot({
  client,
  evaluation,
  layer,
  style,
  vectorHash,
  ready,
  camera,
  changed,
  open,
}: {
  client: Client
  evaluation: Evaluation
  layer: Layer
  vectorHash?: string
  style: Scale & Pick<Style, 'axes' | 'edges' | 'volumeStyle' | 'nodeLocation' | 'divisions' | 'contourLevels' | 'flow'>
  ready: boolean
  camera?: Camera
  changed: () => void
  open: (view: ResultView) => void
}) {
  const { run, revision, artifact, source } = layer
  const mesh = source!.mesh_hash
  const frame = source && source.quantity.study !== 'stationary' ? source.quantity.frame : undefined
  const address = useMemo(
    () => ({ run: run!, revision, artifact: artifact!, mesh, frame, ...evaluation }),
    [run, revision, artifact, mesh, frame, evaluation],
  )
  const [history, setHistory] = useState<Entry[]>([])
  const [plot, identify] = useState('')
  const [title, label] = useState('')
  const [annotation, setAnnotation] = useState('')
  const [keepAnnotation, includeAnnotation] = useState(true)
  const marker = source?.quantity.selection === 'all domains' &&
    (source.quantity.study === 'stationary' || source.quantity.study === 'time') &&
    source.quantity.configuration === 'undeformed' ? style.nodeLocation : undefined
  useEffect(() => {
    setAnnotation(marker?.label ?? '')
    includeAnnotation(true)
  }, [marker])
  const [index, select] = useState(-1)
  const [busy, wait] = useState(true)
  const [message, notify] = useState('')
  const [failed, setFailed] = useState(false)
  const [refresh, reload] = useState(0)
  useEffect(() => {
    let active = true
    setFailed(false)
    wait(true)
    client
      .query<{ plot: string; revisions: Entry[] }>({ op: 'plot-history', ...address })
      .then((result) => {
        if (active) {
          identify(result.plot)
          setHistory(result.revisions)
          select(-1)
          notify('')
        }
      })
      .catch((error) => {
        if (active) {
          setFailed(true)
          notify(explain(error))
        }
      })
      .finally(() => {
        if (active) wait(false)
      })
    return () => {
      active = false
    }
  }, [client, address, refresh])
  async function save() {
    wait(true)
    const cut = layer.cut
    const { divisions, contourLevels, flow } = style
    const display: PlotDisplay = {
      divisions: validIntervals(divisions) ? divisions : undefined,
      contourLevels: validContourLevels(contourLevels) ? contourLevels : undefined,
      flow: vectorHash && flow && (flow.density === 6 || flow.density === 12 || flow.density === 24)
        ? { ...flow, density: flow.density, checksum: vectorHash }
        : undefined,
      palette: style.palette,
      limits: style.limits,
      center: style.centerK,
      title: title.trim() || undefined,
      camera: camera ? {
        ...camera, position: xyz(camera.position), target: xyz(camera.target), up: xyz(camera.up),
      } : undefined,
      axes: style.axes,
      edges: style.edges,
      annotation: marker && keepAnnotation ? { end: marker.end, node: marker.node, label: annotation.trim() || undefined } : undefined,
      deformation: layer.deformation,
      volume: layer.volume ? { resolution: layer.volume, ...style.volumeStyle } : undefined,
      plane: cut
        ? {
            normal: [cut.normal[0], cut.normal[1], cut.normal[2]],
            position: cut.position,
            additional: cut.additional?.length === 2 ? [cut.additional[0], cut.additional[1]]
              : cut.additional?.length === 1 ? [cut.additional[0]] : undefined,
            additionalNormals: cut.additionalNormals?.length === 2
              ? [cut.additionalNormals[0] && xyz(cut.additionalNormals[0]), cut.additionalNormals[1] && xyz(cut.additionalNormals[1])]
              : cut.additionalNormals?.length === 1 ? [cut.additionalNormals[0] && xyz(cut.additionalNormals[0])] : undefined,
            additionalLevels: cut.additionalLevels?.length === 2 ? [cut.additionalLevels[0], cut.additionalLevels[1]]
              : cut.additionalLevels?.length === 1 ? [cut.additionalLevels[0]] : undefined,
            level: cut.level,
            contours: cut.contours === 8 ? 8 : 0,
            outline: cut.outline,
          }
        : undefined,
    }
    try {
      const entry = await client.query<Entry>({
        op: 'save-plot',
        ...address,
        previous: history[0]?.version ?? 0,
        key: crypto.randomUUID().replaceAll('-', ''),
        display,
      })
      setHistory([entry, ...history].slice(0, 32))
      select(0)
      notify('Saved plot v' + entry.version + ' in project.')
      changed()
    } catch (error) {
      setFailed(true)
      notify(
        (error as { error?: string }).error === 'stale-plot'
          ? 'Plot changed in another session. Reload versions before saving.'
          : explain(error),
      )
    } finally {
      wait(false)
    }
  }
  async function restore() {
    const entry = history[Math.max(index, 0)]
    if (!entry || !plot) return
    wait(true)
    try {
      open(await readSavedPlot(client, { plot, version: entry.version }))
    } catch (error) {
      notify(explain(error))
    } finally {
      wait(false)
    }
  }
  return (
    <div className="row wrap">
      <label>
        Plot name
        <input type="text" value={title} onChange={event => label(event.target.value)} maxLength={120}
          placeholder="Optional" />
      </label>
      {marker && <>
        <label><input type="checkbox" checked={keepAnnotation}
          onChange={event => includeAnnotation(event.target.checked)} /> Include extremum annotation</label>
        {keepAnnotation && <label>
          Annotation label
          <input value={annotation} onChange={event => setAnnotation(event.target.value)} maxLength={60} />
        </label>}
      </>}
      <button
        disabled={busy || !ready || failed}
        title={
          failed
            ? 'Reload versions before saving.'
            : !ready
              ? 'Wait for the plotted field to load.'
              : 'Save the current view and color scale in this project.'
        }
        onClick={save}
      >
        Save plot to project
      </button>
      {history.length > 0 && (
        <>
          <select
            aria-label="Saved plot version"
            disabled={busy}
            value={index < 0 ? 0 : index}
            onChange={(e) => select(Number(e.target.value))}
          >
            {history.map(({ version, display }, i) => (
              <option key={version} value={i}>
                v{version} ·{' '}
                {display.title && display.title + ' · '}
                {display.volume ? 'Volume rendering' : display.plane?.level != null
                  ? (display.plane.additionalLevels ? 'Isosurfaces · ' : 'Isosurface · ') +
                    [display.plane.level, ...(display.plane.additionalLevels ?? [])].join(', ') : display.plane?.additional
                  ? (display.plane.additionalNormals ? 'Sections' : 'Parallel sections')
                  : display.plane ? 'Section' : display.deformation ? 'Deformed surface' : 'Surface'}
                {display.divisions && ' · ' + (display.divisions - 1) + ' contours'}
                {display.contourLevels && ' · ' + display.contourLevels.length + ' explicit contour levels'}
                {display.flow && ' · ' + display.flow.mode}
              </option>
            ))}
          </select>
          <button disabled={busy} onClick={restore}>
            Open plot
          </button>
        </>
      )}
      {message && <small role="status">{message}</small>}
      {failed && !busy && <button onClick={() => reload(refresh + 1)}>Reload versions</button>}
    </div>
  )
}
