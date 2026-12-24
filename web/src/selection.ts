import type { Camera, Manifest } from './scene'
export type Intent = 'replace' | 'add' | 'toggle'
export type Filter = 'boundary' | 'contact'
export type Query = { point?: number[]; box?: number[]; intent: Intent; filter: Filter }
export type BoundarySet = Pick<Manifest, 'project' | 'component' | 'build' | 'revision' | 'topology'> & {
  ids: number[]
}
// Future names store an independent identity and require native remapping after edits.
export type NamedSet = { name: string; revision: number; selection: BoundarySet }
export function sameBuild(a: Omit<BoundarySet, 'ids'>, b: Omit<BoundarySet, 'ids'>) {
  return (
    a.project === b.project &&
    a.revision === b.revision &&
    a.component === b.component &&
    a.build === b.build &&
    a.topology === b.topology
  )
}
export function combine(previous: number[], hits: number[], intent: Intent) {
  const next = new Set(intent === 'replace' ? [] : previous)
  for (const id of new Set(hits)) {
    if (intent === 'toggle' && next.has(id)) next.delete(id)
    else next.add(id)
  }
  return [...next].sort((a, b) => a - b)
}
export function eligible(m: Manifest, filter: Filter) {
  return filter === 'contact' ? m.terminals.map((t) => t.ref.number) : Object.keys(m.signatures).map(Number)
}
export function fraction(
  x: number,
  y: number,
  b: { left: number; top: number; width: number; height: number },
) {
  return [(x - b.left) / b.width, (y - b.top) / b.height]
}
// VTK camera defaults: vertical field angle, centred view, square pixels.
// Both gesture and projection use the same normalized top-left coordinate space.
export function projectPoints(xyz: Float64Array, c: Camera, aspect: number) {
  const unit = (v: number[]) => {
    const n = Math.hypot(...v)
    return v.map((x) => x / n)
  }
  const cross = ([a, b, d]: number[], [x, y, z]: number[]) => [b * z - d * y, d * x - a * z, a * y - b * x]
  const offset = c.target.map((v, i) => v - c.position[i]),
    forward = unit(offset),
    right = unit(cross(forward, c.up)),
    up = cross(right, forward)
  const points = new Float64Array((xyz.length / 3) * 2),
    slope = Math.tan((c.angle * Math.PI) / 360)
  for (let i = 0, j = 0; i < xyz.length; i += 3, j += 2) {
    const x = xyz[i] - c.position[0],
      y = xyz[i + 1] - c.position[1],
      z = xyz[i + 2] - c.position[2]
    const dot = (a: number[]) => x * a[0] + y * a[1] + z * a[2]
    const half = c.parallel ? c.scale : dot(forward) * slope
    if (!(half > 0)) throw Error('Fit the view before selecting across the camera plane')
    points[j] = 0.5 + dot(right) / (2 * half * aspect)
    points[j + 1] = 0.5 - dot(up) / (2 * half)
  }
  return points
}
// Left-to-right contains every child of a native face. Right-to-left intersects
// any child. Both queries pass through occluding geometry and include contact.
export function boxHits(uv: Float64Array, tri: Int32Array, faces: Int32Array, [x, y, u, v]: number[]) {
  const l = Math.min(x, u),
    r = Math.max(x, u),
    t = Math.min(y, v),
    b = Math.max(y, v)
  const window = x <= u,
    result = new Set<number>(),
    excluded = new Set<number>()
  function overlaps(i: number, j: number, k: number) {
    // Separating axis perpendicular to this triangle edge.
    const dx = uv[j] - uv[i],
      dy = uv[j + 1] - uv[i + 1]
    const side = (s: number, h: number) => dx * (h - uv[i + 1]) - dy * (s - uv[i])
    const d = side(uv[k], uv[k + 1])
    return (
      d === 0 ||
      (d > 0 ? side(dy > 0 ? l : r, dx > 0 ? b : t) >= 0 : side(dy > 0 ? r : l, dx > 0 ? t : b) <= 0)
    )
  }
  for (let n = 0; n < faces.length; n++) {
    const face = faces[n]
    if (window ? excluded.has(face) : result.has(face)) continue
    const i = 2 * tri[n * 3],
      j = 2 * tri[n * 3 + 1],
      k = 2 * tri[n * 3 + 2]
    const left = Math.min(uv[i], uv[j], uv[k]),
      right = Math.max(uv[i], uv[j], uv[k])
    const top = Math.min(uv[i + 1], uv[j + 1], uv[k + 1]),
      bottom = Math.max(uv[i + 1], uv[j + 1], uv[k + 1])
    if (window) {
      if (left < l || right > r || top < t || bottom > b) {
        excluded.add(face)
        result.delete(face)
      } else result.add(face)
    } else if (
      left <= r &&
      right >= l &&
      top <= b &&
      bottom >= t &&
      overlaps(i, j, k) &&
      overlaps(j, k, i) &&
      overlaps(k, i, j)
    )
      result.add(face)
  }
  return [...result].sort((a, b) => a - b)
}
