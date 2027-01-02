import type { Layer, Style, Cut } from './scene'
import { maps } from './colors.ts'
import { validContourLevels } from './isolines.ts'

export type Scale = Pick<Style, 'palette' | 'centerK' | 'limits'>

// The same array supports several components and invariants with different scales.
export function cutKey(layer: Layer) {
  const s = layer.source
  if (!s) return ''
  const q = s.quantity,
    e = s.evaluation
  return (
    'cut-v2/' +
    JSON.stringify([
      layer.project,
      layer.revision,
      layer.run,
      layer.artifact,
      s.study,
      s.attempt,
      s.input_hash,
      s.mesh_hash,
      s.field_hash,
      q.field,
      q.unit,
      q.frame,
      q.step,
      q.association,
      q.configuration,
      q.selection,
      e?.field,
      e?.checksum,
      e?.name,
      e?.derived,
    ])
  )
}
export function legacyKey(layer: Layer) {
  // Original cuts only encoded the plane. Only the original primary field can import one.
  return layer.source && !layer.source.evaluation
    ? ['cut-v1', layer.project, layer.run, layer.artifact].join('/')
    : undefined
}
export function saveView(layer: Layer, style: Scale, contourLevels?: number[]) {
  const { palette, centerK, limits } = style
  return JSON.stringify({ dataset: cutKey(layer), plane: layer.cut, scale: { palette, centerK, limits },
    contourLevels: layer.cut && layer.cut.level == null && !layer.cut.contours ? contourLevels : undefined })
}
export function readView(layer: Layer, text: string): { plane: Cut; scale?: Scale; contourLevels?: number[] } {
  const saved = JSON.parse(text)
  const legacy = legacyKey(layer)
  if (legacy && saved.dataset === legacy) return { plane: saved.plane }
  if (
    !layer.source ||
    saved.dataset !== cutKey(layer) ||
    !saved.scale ||
    typeof saved.scale !== 'object' ||
    Array.isArray(saved.scale)
  )
    throw Error()
  const { palette, centerK, limits } = saved.scale
  if (palette !== undefined && (typeof palette !== 'string' || !Object.hasOwn(maps, palette))) throw Error()
  if (centerK !== undefined && !Number.isFinite(centerK)) throw Error()
  if (
    limits !== undefined &&
    limits !== 'symmetric' &&
    !(
      Array.isArray(limits) &&
      limits.length === 2 &&
      limits.every(Number.isFinite) &&
      limits[0] < limits[1] &&
      Number.isFinite(limits[1] - limits[0])
    )
  )
    throw Error()
  const levels = saved.contourLevels
  if (levels !== undefined && (!validContourLevels(levels) || !saved.plane ||
      saved.plane.level != null || saved.plane.contours)) throw Error()
  return { plane: saved.plane, scale: { palette, centerK, limits },
    ...(levels !== undefined ? { contourLevels: levels } : {}) }
}


// Keep saved planes portable by storing the same normalized mesh fraction.
export function sectionPosition(span: [number, number], offset: number) {
  const [lo, hi] = span
  if (!Number.isFinite(lo) || !Number.isFinite(hi) || !(lo < offset && offset < hi)) return
  const ratio = (offset-lo)/(hi-lo)
  return ratio > 0 && ratio < 1 ? ratio : undefined
}
