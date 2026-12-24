import { side, type Plane } from './selection.ts'

export type Shell = { number: number; faces: number[]; alpha: number }
type Point = number[]
type Edge = { a: Point; b: Point }
export type Fill = { domain: number; alpha: number; xyz: Float64Array; contour: Float64Array; area: number }

// Intersect each shell separately, then sweep the closed segments in plane
// coordinates. Pair crossings by parity across ALL loops of a domain so a
// cavity (or an island inside it) needs no tessellation winding convention.
export function sectionFill(
  xyz: Float64Array,
  tri: Int32Array,
  faces: Int32Array,
  shells: Shell[],
  p: Plane,
): Fill[] {
  const dominant = p.normal.map(Math.abs).indexOf(Math.max(...p.normal.map(Math.abs)))
  const x = (dominant + 1) % 3,
    y = (dominant + 2) % 3
  const groups = new Map<number, Edge[]>()
  const byFace = new Map<number, Edge[][]>()
  for (const shell of shells) {
    const list: Edge[] = []
    groups.set(shell.number, list)
    for (const id of shell.faces) {
      const owners = byFace.get(id) || []
      owners.push(list)
      byFace.set(id, owners)
    }
  }
  const dist = Float64Array.from({ length: xyz.length / 3 }, (_, i) => side(xyz, i, p))
  // Always interpolate from the negative endpoint. A mesh edge shared
  // between packet faces then produces exactly the same cut coordinates.
  function cross(i: number, j: number) {
    if (dist[i] > 0) [i, j] = [j, i]
    const t = dist[i] / (dist[i] - dist[j])
    return [0, 1, 2].map((k) => xyz[3 * i + k] + t * (xyz[3 * j + k] - xyz[3 * i + k]))
  }
  let budget = 120000
  for (let f = 0; f < faces.length; f++) {
    const lists = byFace.get(faces[f])
    if (!lists) continue
    const i = tri[3 * f],
      j = tri[3 * f + 1],
      k = tri[3 * f + 2]
    if (dist[i] === 0 && dist[j] === 0 && dist[k] === 0) throw Error('Plane coincides with a native face')
    const a = dist[i] > 0,
      b = dist[j] > 0,
      c = dist[k] > 0
    if (a === b && b === c) continue
    let u = a !== b ? cross(i, j) : cross(i, k),
      v = b !== c ? cross(j, k) : cross(i, k)
    if (u[x] === v[x] && u[y] === v[y]) continue
    if (u[x] > v[x] || (u[x] === v[x] && u[y] > v[y])) [u, v] = [v, u]
    for (const list of lists) {
      if (--budget < 0) throw Error('Contour budget')
      list.push({ a: u, b: v })
    }
  }
  const result: Fill[] = []
  for (const shell of shells) {
    const raw = groups.get(shell.number)!
    if (!raw.length) continue
    const unique = new Map<string, Edge>()
    for (const edge of raw) {
      const key = edge.a.join() + ':' + edge.b.join()
      // Two triangles tangent along a mesh edge have zero section area.
      if (unique.has(key)) unique.delete(key)
      else unique.set(key, edge)
    }
    const degree = new Map<string, number>(),
      events = new Map<number, Edge[]>()
    for (const edge of unique.values()) {
      for (const point of [edge.a, edge.b]) {
        const id = point.join()
        degree.set(id, (degree.get(id) || 0) + 1)
        const changes = events.get(point[x]) || []
        changes.push(edge)
        events.set(point[x], changes)
      }
    }
    if ([...degree.values()].some((n) => n !== 2)) throw Error('Open or branching contour')
    const positions: number[] = [],
      active = new Set<Edge>()
    const at = (e: Edge, u: number) => {
      if (u === e.a[x]) return e.a
      if (u === e.b[x]) return e.b
      const t = (u - e.a[x]) / (e.b[x] - e.a[x])
      return e.a.map((v, i) => v + t * (e.b[i] - v))
    }
    let area = 0,
      prev = 0
    for (const u of [...events.keys()].sort((a, b) => a - b)) {
      if (active.size % 2) throw Error('Odd section parity')
      budget -= active.size
      if (budget < 0) throw Error('Strip budget')
      const strip = [...active]
        .map((e) => [at(e, prev), at(e, u)])
        .sort(([l, r], [s, t]) => l[y] - s[y] + (r[y] - t[y]))
      for (let i = 0; i < strip.length; i++) {
        const [l, r] = strip[i]
        if (i && (l[y] < strip[i - 1][0][y] || r[y] < strip[i - 1][1][y])) throw Error('Crossed contour')
        if (i % 2) {
          const [a, b] = strip[i - 1]
          if (r[y] > b[y]) positions.push(...a, ...b, ...r)
          if (l[y] > a[y]) positions.push(...a, ...r, ...l)
          area += ((u - prev) * (l[y] - a[y] + (r[y] - b[y]))) / (2 * Math.abs(p.normal[dominant]))
        }
      }
      for (const e of events.get(u)!) {
        if (e.a[x] === e.b[x]) continue
        if (e.a[x] === u) active.add(e)
        else active.delete(e)
      }
      prev = u
    }
    if (active.size || !Number.isFinite(area)) throw Error('Invalid section')
    if (area > 0)
      result.push({
        domain: shell.number,
        alpha: shell.alpha,
        xyz: Float64Array.from(positions),
        contour: Float64Array.from([...unique.values()].flatMap((e) => [...e.a, ...e.b])),
        area,
      })
  }
  return result
}
