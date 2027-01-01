import { validFlow } from './flowLines.ts'
import { validContourLevels, validIntervals } from './isolines.ts'
import { maps } from './colors.ts'
import type { Camera, Layer, NodeLocation, Style } from './scene'
import { validAnimationSettings, type AnimationSettings } from './animationPng.ts'
import { validVolumeCrop } from './volumeCropBounds.ts'

type ResultStyle = Pick<Style, 'palette' | 'centerK' | 'limits' | 'axes' | 'edges' | 'divisions' | 'contourLevels' | 'flow' | 'volumeStyle'>
export type ResultAppearance = { camera?: Camera; style?: ResultStyle; animation?: AnimationSettings }
export type ResultView = ResultAppearance & {
  layer: Layer
  annotation?: NodeLocation
  annotationRef?: { plot: string; version: number }
}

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
  const ref = saved.annotationRef
  const annotationRef = ref && typeof ref.plot === 'string' && /^[a-f0-9]{64}$/.test(ref.plot) &&
    Number.isSafeInteger(ref.version) && ref.version > 0 ? { plot: ref.plot, version: ref.version } : undefined
  return { layer, ...restoreAppearance(saved), annotationRef }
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
    ...(validAnimationSettings(saved.animation) ? { animation: saved.animation } : {}),
    style: s && {
      ...(validFlow(s.flow) ? {flow:s.flow} : {}),
      ...(s.volumeStyle && s.volumeStyle.opacity >= .05 && s.volumeStyle.opacity <= 1 &&
        s.volumeStyle.floor >= 0 && s.volumeStyle.floor < 1 ? { volumeStyle: {
          ...s.volumeStyle, crop: validVolumeCrop(s.volumeStyle.crop) ? s.volumeStyle.crop : undefined,
        } } : {}),
      ...(validContourLevels(s.contourLevels) ? { contourLevels: s.contourLevels } :
        validIntervals(s.divisions) ? { divisions: s.divisions } : {}),
      palette: s.palette && Object.hasOwn(maps, s.palette) ? s.palette : undefined,
      limits: validLimits ? s.limits : undefined,
      centerK: Number.isFinite(s.centerK) ? s.centerK : undefined,
      axes: typeof s.axes === 'boolean' ? s.axes : true,
      edges: typeof s.edges === 'boolean' ? s.edges : false,
    },
  }
}

// Retain spatial context when comparing two quantities on the very same
// solution. Scalar limits, isovalues and deformation belong to the old field.
export function compareField(saved: ResultView | undefined, layer: Layer): ResultView | undefined {
  const old = saved?.layer
  const from = old?.source, to = layer.source
  if (!old || !from || !to || from.temporal || to.temporal || !from.mesh_hash || from.mesh_hash !== to.mesh_hash ||
      old.project !== layer.project || old.run !== layer.run || old.artifact !== layer.artifact ||
      old.revision !== layer.revision || from.quantity.study !== to.quantity.study ||
      from.quantity.frame !== to.quantity.frame || from.quantity.configuration !== 'undeformed' ||
      to.quantity.configuration !== 'undeformed' || from.quantity.selection !== 'all domains' ||
      to.quantity.selection !== 'all domains' || layer.cut || old.cut?.level != null || old.volume || layer.volume ||
      old.deformation || layer.deformation || old.mirrored || layer.mirrored) return
  const style = saved?.style
  return { layer: { ...layer, cut: old.cut }, camera: saved?.camera, animation: saved?.animation,
    style: style && { ...(from.difference || to.difference ? {} : {palette: style.palette}),
      axes: style.axes, edges: style.edges,
      divisions: style.divisions, flow: style.flow } }
}
