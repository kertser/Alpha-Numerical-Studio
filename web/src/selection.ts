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
function cameraBasis(c: Camera) {
  const unit = (v: number[]) => {
    const n = Math.hypot(...v)
    return v.map((x) => x / n)
  }
  const cross = ([a, b, d]: number[], [x, y, z]: number[]) => [b * z - d * y, d * x - a * z, a * y - b * x]
  const offset = c.target.map((v, i) => v - c.position[i]),
    forward = unit(offset),
    right = unit(cross(forward, c.up)),
    up = cross(right, forward)
  return { forward, right, up }
}

// Cache the projected spans only for an explicit fit. No scan of a large
// mesh is required when a sibling dock or the legend changes the aspect.
export function fitScale(span: Camera['fitSpan'], aspect: number) {
  if (!Array.isArray(span) || span.length !== 2 || !span.every(n => Number.isFinite(n) && n >= 0 && n < 1e12) ||
      !Number.isFinite(aspect) || aspect <= 0) return
  const scale = Math.max(span[0] / aspect, span[1]) / 1.64
  return Number.isFinite(scale) && scale >= 1e-12 ? scale : undefined
}

// VTK's enclosing sphere reserves the same diameter in both directions.
// Fit in projected coordinates so long parts also fill a wide graphics panel.
export function fitParallel(xyz: Float64Array, c: Camera, aspect: number) {
  if (!c.parallel || !Number.isFinite(aspect) || aspect <= 0 || !xyz.length) return
  const { right, up } = cameraBasis(c)
  let left = Infinity, bottom = Infinity, top = -Infinity, end = -Infinity
  for (let i = 0; i < xyz.length; i += 3) {
    const x = xyz[i] - c.target[0], y = xyz[i+1] - c.target[1], z = xyz[i+2] - c.target[2]
    const u = x * right[0] + y * right[1] + z * right[2]
    const v = x * up[0] + y * up[1] + z * up[2]
    left = Math.min(left, u)
    end = Math.max(end, u)
    bottom = Math.min(bottom, v)
    top = Math.max(top, v)
  }
  const fitSpan: [number, number] = [end - left, top - bottom]
  const scale = fitScale(fitSpan, aspect)
  if (!scale) return
  const offset = right.map((v, i) => (v * (end + left) + up[i] * (bottom + top)) / 2)
  return {
    ...c, scale, fitSpan, target: c.target.map((v, i) => v + offset[i]),
    position: c.position.map((v, i) => v + offset[i]),
  }
}

// VTK camera defaults: vertical field angle, centred view, square pixels.
// Both gesture and projection use the same normalized top-left coordinate space.
export function projectPoints(xyz: Float64Array, c: Camera, aspect: number) {
  const { forward, right, up } = cameraBasis(c)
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
function triangleHits(
  uv: Float64Array,
  xyz: Float64Array,
  tri: Int32Array,
  faces: Int32Array,
  c: Camera,
  [x, y]: number[],
  plane: Plane | undefined,
  visit: (id: number, depth: number, a: number, b: number, d: number, wa: number, wb: number, wd: number) => void,
) {
  const dir = c.target.map((v, i) => v - c.position[i])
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
    if (plane) {
      // Perspective-correct interpolation of signed world distance.
      const distance = (i: number) => side(xyz, i, plane) * (c.parallel ? 1 : depth(i))
      if ((1 - u - v) * distance(a) + u * distance(b) + v * distance(d) < 0) continue
    }
    const weight = (i: number, w: number) => c.parallel ? w : w * depth(i) / z
    visit(faces[n], c.parallel ? z : 1 / z, a, b, d, weight(a, 1-u-v), weight(b, u), weight(d, v))
  }
}

export type SurfaceSample = { xyz_m: [number, number, number]; value: number }

// Display triangles can be a linearization of higher-order elements.
// Keep these estimates separate from samples evaluated on the archived field.
export function sampleSurface(
  xyz: Float64Array, tri: Int32Array, faces: Int32Array, values: Float64Array,
  camera: Camera, aspect: number, point: number[],
) {
  let nearest = Infinity
  let sample: SurfaceSample | undefined
  triangleHits(projectPoints(xyz, camera, aspect), xyz, tri, faces, camera, point, undefined,
    (_, depth, a, b, d, wa, wb, wd) => {
      if (!(depth < nearest)) return
      nearest = depth
      const coord = (k: number) => wa * xyz[a*3+k] + wb * xyz[b*3+k] + wd * xyz[d*3+k]
      sample = { xyz_m: [coord(0), coord(1), coord(2)], value: wa * values[a] + wb * values[b] + wd * values[d] }
    })
  return sample
}

export function candidates(
  uv: Float64Array, xyz: Float64Array, tri: Int32Array, faces: Int32Array,
  c: Camera, point: number[], plane?: Plane, hits = new Map<number, number>(),
) {
  triangleHits(uv, xyz, tri, faces, c, point, plane, (id, depth) => {
    hits.set(id, Math.min(depth, hits.get(id) ?? Infinity))
  })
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

// Distance to a projected native polyline or vertex in CSS pixels.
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

// The mapper clips in world metres. Only explicit box and curve queries need
// cut connectivity. Intersection vertices never receive engineering IDs.
export type Plane = { normal: number[]; offset: number; flip: boolean; guide: boolean; open?: boolean }
export function side(xyz: Float64Array, i: number, p: Plane) {
  const [a, b, c] = p.normal
  return (a * xyz[3 * i] + b * xyz[3 * i + 1] + c * xyz[3 * i + 2] - p.offset) * (p.flip ? -1 : 1)
}
export function clippedCells(
  xyz: Float64Array,
  cells: Int32Array,
  ids: Int32Array,
  arity: 2 | 3,
  p: Plane,
) {
  const positions = new Float64Array(xyz.length + ids.length * 6)
  positions.set(xyz)
  const indices = new Int32Array(cells.length * 2),
    names = new Int32Array(ids.length * 2)
  let vertex = xyz.length / 3,
    count = 0
  const polygon = new Int32Array(4)
  for (let i = 0; i < ids.length; i++) {
    let size = 0
    for (let j = 0; j < arity; j++) {
      const a = cells[i * arity + j],
        b = cells[i * arity + ((j + 1) % arity)],
        x = side(xyz, a, p),
        y = side(xyz, b, p)
      if (x >= 0) polygon[size++] = a
      if ((arity === 3 || j === 0) && ((x < 0 && y > 0) || (x > 0 && y < 0))) {
        const t = x / (x - y)
        for (let k = 0; k < 3; k++)
          positions[3 * vertex + k] = xyz[3 * a + k] + t * (xyz[3 * b + k] - xyz[3 * a + k])
        polygon[size++] = vertex++
      }
    }
    for (let end = arity - 1; end < size; end++) {
      indices[count * arity] = polygon[0]
      if (arity === 3) indices[count * 3 + 1] = polygon[end - 1]
      indices[count * arity + arity - 1] = polygon[end]
      names[count++] = ids[i]
    }
  }
  return {
    xyz: positions.subarray(0, vertex * 3),
    cells: indices.subarray(0, count * arity),
    ids: names.subarray(0, count),
  }
}
