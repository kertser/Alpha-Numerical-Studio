import { useState, useEffect, useMemo } from 'react'
import type { PlotDisplay } from '../../experiments/p2/contracts'
import { type Client, explain } from './api'
import type { Cut, Deformation, Evaluation, Layer } from './scene'
import { validIntervals } from './isolines'
import type { FlowStyle } from './flowLines'
import type { Scale } from './cutView'

type Entry = { version: number; display: PlotDisplay }
export function ProjectPlot({
  client,
  evaluation,
  layer,
  style,
  velocityHash,
  ready,
  open,
}: {
  client: Client
  evaluation: Evaluation
  layer: Layer
  velocityHash?: string
  style: Scale & { divisions?: number; flow?: FlowStyle }
  ready: boolean
  open: (plane: Cut | undefined, scale: Scale & { divisions?: number; flow?: FlowStyle }, deformation?: Deformation) => void
}) {
  const { run, revision, artifact, source } = layer
  const mesh = source!.mesh_hash
  const frame = source && source.quantity.study !== 'stationary' ? source.quantity.frame : undefined
  const address = useMemo(
    () => ({ run: run!, revision, artifact: artifact!, mesh, frame, ...evaluation }),
    [run, revision, artifact, mesh, frame, evaluation],
  )
  const [history, setHistory] = useState<Entry[]>([])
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
      .query<{ revisions: Entry[] }>({ op: 'plot-history', ...address })
      .then((result) => {
        if (active) {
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
    const { divisions, flow } = style
    const display: PlotDisplay = {
      divisions: validIntervals(divisions) ? divisions : undefined,
      flow: velocityHash && flow && (flow.density === 6 || flow.density === 12 || flow.density === 24)
        ? { ...flow, density: flow.density, checksum: velocityHash }
        : undefined,
      palette: style.palette,
      limits: style.limits,
      center: style.centerK,
      deformation: layer.deformation,
      plane: cut
        ? {
            normal: [cut.normal[0], cut.normal[1], cut.normal[2]],
            position: cut.position,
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
  function restore(i: number) {
    const { plane, deformation, palette, center, limits, divisions, flow } = history[i].display
    if (flow && flow.checksum !== velocityHash) {
      notify('The saved velocity field is unavailable for this view.')
      return
    }
    open(
      plane ?? undefined,
      {
        palette, centerK: center ?? undefined, limits: limits ?? undefined,
        divisions: divisions ?? undefined,
        flow: flow ? { mode: flow.mode, axis: flow.axis, station: flow.station, density: flow.density } : undefined,
      },
      deformation
        ? {
            scale: deformation.scale ?? 'auto',
            phase_deg: deformation.phase_deg ?? 0,
            outline: deformation.outline ?? false,
          }
        : undefined,
    )
    select(i)
    notify('Opened plot v' + history[i].version + '.')
  }
  return (
    <div className="row wrap">
      <button
        disabled={busy || !ready || failed}
        title={
          failed
            ? 'Reload versions before saving.'
            : !ready
              ? 'Wait for the plotted field to load.'
              : 'Save the current surface or section and color scale in this project.'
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
            onChange={(e) => restore(Number(e.target.value))}
          >
            {history.map(({ version, display }, i) => (
              <option key={version} value={i}>
                v{version} ·{' '}
                {display.plane?.level != null ? 'Isosurface · ' + display.plane.level : display.plane ? 'Section' : display.deformation ? 'Deformed surface' : 'Surface'}
                {display.divisions && ' · ' + (display.divisions - 1) + ' contours'}
                {display.flow && ' · ' + display.flow.mode}
              </option>
            ))}
          </select>
          <button disabled={busy} onClick={() => restore(Math.max(index, 0))}>
            Open plot
          </button>
        </>
      )}
      {message && <small role="status">{message}</small>}
      {failed && !busy && <button onClick={() => reload(refresh + 1)}>Reload versions</button>}
    </div>
  )
}
