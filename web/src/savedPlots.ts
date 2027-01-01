import type { PlotDisplay } from '../../experiments/p2/contracts'
import type { Client } from './api'
import type { ResultView } from './resultView'
import type { FieldSource, NodeLocation } from './scene'
import { fieldLabel } from './fieldCatalogue'

export type PlotReference = { plot: string; version: number }
export type SavedPlot = PlotReference & {
  title?: string | null
  run: string
  revision: number
  field: string
  name: string
  representation: string
}

export function savedPlotTitle(plot: SavedPlot) {
  return plot.title || (plot.name === plot.field ? fieldLabel(plot.field) : plot.name)
}

export async function readSavedPlot(client: Client, entry: PlotReference, signal?: AbortSignal): Promise<ResultView> {
  const { source, display, annotation } = await client.query<PlotReference & {
    source: FieldSource; display: PlotDisplay; annotation?: NodeLocation
  }>({
    op: 'project-plots', entry: { plot: entry.plot, version: entry.version },
  }, signal)
  const { plane, volume, deformation, palette, center, limits, divisions, contourLevels, flow, camera, axes, edges } = display
  return {
    annotation,
    annotationRef: annotation ? { plot: entry.plot, version: entry.version } : undefined,
    layer: {
      project: source.project, revision: source.revision, run: source.run, artifact: source.artifact, source,
      cut: plane ? { ...plane, level: plane.level ?? undefined } : undefined,
      volume: volume?.resolution,
      deformation: deformation ? {
        scale: deformation.scale ?? 'auto', phase_deg: deformation.phase_deg ?? 0, outline: deformation.outline ?? false,
      } : undefined,
    },
    style: {
      palette, centerK: center ?? undefined, limits: limits ?? undefined, divisions: divisions ?? undefined,
      contourLevels: contourLevels ?? undefined,
      axes: axes ?? true, edges: edges ?? !!(plane?.contours || plane?.outline),
      volumeStyle: volume ? { opacity: volume.opacity ?? .65, floor: volume.floor ?? 0, crop: volume.crop } : undefined,
      flow: flow ? { mode: flow.mode, axis: flow.axis, station: flow.station, density: flow.density } : undefined,
    },
    camera: camera ? {
      ...camera, fitSpan: camera.fitSpan?.length === 2 ? [camera.fitSpan[0], camera.fitSpan[1]] : undefined,
    } : undefined,
  }
}
