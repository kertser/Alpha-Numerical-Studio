import { validFlow } from './flowLines.ts'
import { validIntervals } from './isolines.ts'
import { maps } from './colors.ts'
import type { Camera, Layer, Style } from './scene'

type ResultStyle = Pick<Style, 'palette' | 'centerK' | 'limits' | 'axes' | 'edges' | 'divisions' | 'flow'>
export type ResultAppearance = { camera?: Camera; style?: ResultStyle }
export type ResultView = ResultAppearance & { layer: Layer }

export function restoreResult(
  saved: ResultView | undefined,
  project: string,
  revision: number,
): ResultView | undefined {
  const layer = saved?.layer
  if (
    !saved ||
    !layer?.source ||
    layer.project !== project ||
    !Number.isSafeInteger(layer.revision) ||
    layer.revision < 1 ||
    layer.revision > revision ||
    typeof layer.run !== 'string' ||
    !/^[a-f0-9]{32}$/.test(layer.run) ||
    typeof layer.artifact !== 'string' ||
    !/^[a-f0-9]{64}$/.test(layer.artifact) ||
    !layer.source.quantity ||
    layer.source.artifact !== layer.artifact ||
    layer.source.run !== layer.run
  )
    return
  return { layer, ...restoreAppearance(saved) }
}

export function restoreAppearance(saved: ResultAppearance = {}): ResultAppearance {
  const camera = saved.camera
  const validCamera =
    camera &&
    [camera.position, camera.target, camera.up].every(
      (vector) =>
        Array.isArray(vector) &&
        vector.length === 3 &&
        vector.every((entry) => Number.isFinite(entry) && Math.abs(entry) < 1e12),
    ) &&
    Math.hypot(...camera.up) > 0 &&
    Math.hypot(...camera.position.map((value, axis) => value - camera.target[axis])) > 0 &&
    Number.isFinite(camera.scale) &&
    camera.scale > 0 &&
    Number.isFinite(camera.angle) &&
    camera.angle > 0 &&
    camera.angle < 180 &&
    typeof camera.parallel === 'boolean'
  const s = saved.style
  const validLimits =
    s?.limits === 'symmetric' ||
    (Array.isArray(s?.limits) &&
      s.limits.length === 2 &&
      s.limits.every(Number.isFinite) &&
      s.limits[0] < s.limits[1] &&
      Number.isFinite(s.limits[1] - s.limits[0]))
  return {
    camera: validCamera ? camera : undefined,
    style: s && {
      ...(validFlow(s.flow) ? {flow:s.flow} : {}),
      ...(validIntervals(s.divisions) ? { divisions: s.divisions } : {}),
      palette: s.palette && Object.hasOwn(maps, s.palette) ? s.palette : undefined,
      limits: validLimits ? s.limits : undefined,
      centerK: Number.isFinite(s.centerK) ? s.centerK : undefined,
      axes: typeof s.axes === 'boolean' ? s.axes : true,
      edges: typeof s.edges === 'boolean' ? s.edges : false,
    },
  }
}
