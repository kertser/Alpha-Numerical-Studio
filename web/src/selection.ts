import type { Camera, Manifest } from './scene'
export type Intent = 'replace' | 'add' | 'toggle'
export type Filter = 'boundary' | 'contact'
export type Query = {
  hover?: number
  through?: boolean
  point?: number[]
  box?: number[]
  intent: Intent
  filter: Filter
}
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
    // Projected edge-on triangles and polylines straddle the box on both sides.
    const max = side(dy > 0 ? l : r, dx > 0 ? b : t)
    const min = side(dy > 0 ? r : l, dx > 0 ? t : b)
    return (d < 0 || max >= 0) && (d > 0 || min <= 0)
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

// Through-depth click on the same display triangles as VTK. Perspective depth
// uses reciprocal interpolation. A shared diagonal must yield only one face.
export function candidates(
  uv: Float64Array,
  xyz: Float64Array,
  tri: Int32Array,
  faces: Int32Array,
  c: Camera,
  [x, y]: number[],
) {
  const dir = c.target.map((v, i) => v - c.position[i]),
    hits = new Map<number, number>()
  function depth(i: number) {
    const z = dir.reduce((s, v, j) => s + v * (xyz[i * 3 + j] - c.position[j]), 0)
    return c.parallel ? z : 1 / z
  }
  for (let n = 0; n < faces.length; n++) {
    const a = tri[n * 3],
      b = tri[n * 3 + 1],
      d = tri[n * 3 + 2]
    const dx = x - uv[2 * a],
      dy = y - uv[2 * a + 1],
      bx = uv[2 * b] - uv[2 * a],
      by = uv[2 * b + 1] - uv[2 * a + 1],
      cx = uv[2 * d] - uv[2 * a],
      cy = uv[2 * d + 1] - uv[2 * a + 1],
      det = bx * cy - by * cx
    if (Math.abs(det) < 1e-16) continue
    const u = (dx * cy - dy * cx) / det,
      v = (dy * bx - dx * by) / det
    if (u < -1e-10 || v < -1e-10 || u + v > 1 + 1e-10) continue
    const z = (1 - u - v) * depth(a) + u * depth(b) + v * depth(d)
    hits.set(faces[n], Math.min(c.parallel ? z : 1 / z, hits.get(faces[n]) ?? Infinity))
  }
  return [...hits.keys()].sort((a, b) => hits.get(a)! - hits.get(b)!)
}

export function parseIds(text: string, valid: number[]) {
  const allowed = new Set(valid),
    ids = new Set<number>()
  for (const token of text.trim().split(/[,\s]+/)) {
    if (!/^\d{1,6}(-\d{1,6})?$/.test(token)) throw Error('Use IDs or ranges such as 1, 3-5')
    const [a, b = a] = token.split('-').map(Number)
    if (b < a || b - a >= allowed.size) throw Error('Invalid range')
    for (let i = a; i <= b; i++) {
      if (!allowed.has(i)) throw Error('Unknown entity ' + i)
      ids.add(i)
    }
  }
  return [...ids]
}

// Distance to a projected native polyline or vertex in backing pixels.
// Box queries test whole polylines for containment and segment intersection for crossing.
export function detailHits(
  uv: Float64Array,
  lines: Int32Array,
  curves: Int32Array,
  vertices: number,
  points: boolean,
  q: Query,
  width: number,
  height: number,
) {
  const n = points ? vertices : curves.length,
    hits = new Map<number, number>()
  const first = uv.length / 2 - vertices
  if (q.box) {
    const indices = new Int32Array(3 * n)
    for (let i = 0; i < n; i++) {
      const a = points ? first + i : lines[2 * i],
        b = points ? a : lines[2 * i + 1]
      indices.set([a, b, b], 3 * i)
    }
    return boxHits(uv, indices, points ? Int32Array.from({ length: n }, (_, i) => i + 1) : curves, q.box)
  }
  const [x, y] = q.point!
  for (let i = 0; i < n; i++) {
    const a = points ? first + i : lines[2 * i],
      b = points ? a : lines[2 * i + 1]
    const dx = (uv[2 * b] - uv[2 * a]) * width,
      dy = (uv[2 * b + 1] - uv[2 * a + 1]) * height
    const px = (x - uv[2 * a]) * width,
      py = (y - uv[2 * a + 1]) * height
    const t = Math.min(1, Math.max(0, (px * dx + py * dy) / (dx * dx + dy * dy || 1)))
    const dist = Math.hypot(px - t * dx, py - t * dy),
      id = points ? i + 1 : curves[i]
    if (dist < 9) hits.set(id, Math.min(dist, hits.get(id) ?? Infinity))
  }
  return [...hits.keys()].sort((a, b) => hits.get(a)! - hits.get(b)!)
}

// A window must contain every displayed member of a body or object.
// A crossing or click takes its order from the first intersected member.
export function collectGroups(
  members: number[],
  groups: { number: number; down: number[] }[],
  window: boolean,
) {
  const rank = new Map<number, number>()
  members.forEach((v, i) => {
    if (!rank.has(v)) rank.set(v, i)
  })
  const matches: { number: number; order: number }[] = []
  for (const group of groups) {
    const hits = group.down.filter((n) => rank.has(n))
    if (hits.length && (!window || hits.length === group.down.length))
      matches.push({ number: group.number, order: Math.min(...hits.map((n) => rank.get(n)!)) })
  }
  return matches.sort((a, b) => a.order - b.order).map((m) => m.number)
}
