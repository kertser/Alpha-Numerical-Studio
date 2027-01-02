// Display on a linear triangulation of a verified planar vector field.
// Streamline distance is arc length, never elapsed time.
export type FlowStyle = { mode: 'arrows' | 'streamlines'; axis: 0 | 1; station: number; density: number }
export const initialFlow: FlowStyle = { mode: 'streamlines', axis: 0, station: 10, density: 6 }
export function validFlow(flow?: FlowStyle) {
  return (
    flow &&
    ['arrows', 'streamlines'].includes(flow.mode) &&
    (flow.axis === 0 || flow.axis === 1) &&
    Number.isInteger(flow.station) &&
    flow.station > 0 &&
    flow.station < 100 &&
    [6, 12, 24].includes(flow.density)
  )
}

type Point = [number, number]
type Weights = [number, number, number]
type Position = { p: Point; w: Weights; i: number }
type Section = { start: number; end: number; i: number }
export function flowLines(
  xyz: Float64Array,
  tri: Int32Array,
  uv: Float64Array,
  options: FlowStyle,
  background?: Float64Array,
) {
  const { mode, axis, station, density } = options
  const low = [Infinity, Infinity],
    high = [-Infinity, -Infinity]
  let peak = 0
  for (let j = 0; j < xyz.length / 3; j++) {
    peak = Math.max(peak, Math.hypot(uv[2 * j], uv[2 * j + 1]))
    for (let k = 0; k < 2; k++) {
      low[k] = Math.min(low[k], xyz[3 * j + k])
      high[k] = Math.max(high[k], xyz[3 * j + k])
    }
  }
  const span = Math.max(high[0] - low[0], high[1] - low[1])
  const plane = low[axis] + ((high[axis] - low[axis]) * station) / 100
  const output: number[] = [],
    samples: number[] = []
  let shade = 0
  function sample(i: number, w: Weights) {
    if (background)
      shade = w[0] * background[tri[i]] + w[1] * background[tri[i + 1]] + w[2] * background[tri[i + 2]]
  }
  const finish = (count: number) => ({ coordinates: new Float64Array(output), count, peak, plane, samples })
  if (!validFlow(options) || !peak || !Number.isFinite(peak) || !span) return finish(0)

  function weights(i: number, p: Point): Weights | undefined {
    const a = 3 * tri[i],
      b = 3 * tri[i + 1],
      c = 3 * tri[i + 2]
    const bx = xyz[b] - xyz[a],
      by = xyz[b + 1] - xyz[a + 1],
      cx = xyz[c] - xyz[a],
      cy = xyz[c + 1] - xyz[a + 1]
    const x = p[0] - xyz[a],
      y = p[1] - xyz[a + 1],
      det = bx * cy - cx * by
    if (!det) return
    const s = (x * cy - y * cx) / det,
      t = (y * bx - x * by) / det
    return [1 - s - t, s, t]
  }
  function vector({ w, i }: Position): Point {
    const at = (d: number) =>
      w[0] * uv[2 * tri[i] + d] + w[1] * uv[2 * tri[i + 1] + d] + w[2] * uv[2 * tri[i + 2] + d]
    return [at(0), at(1)]
  }
  function line(a: Point, b: Point) {
    if (background) samples.push(shade)
    output.push(a[0], a[1], 0, b[0], b[1], 0)
  }
  function tip(p: Point, x: number, y: number) {
    line([p[0] - x + 0.45 * y, p[1] - y - 0.45 * x], p)
    line(p, [p[0] - x - 0.45 * y, p[1] - y + 0.45 * x])
  }

  // Sample a regular physical grid, not the mesh density.
  if (mode === 'arrows') {
    const step = span / (density * 3)
    const seen = new Set<number>()
    let count = 0,
      work = 0
    for (let i = 0; i < tri.length; i += 3) {
      const bounds = (d: number) => {
        const u = xyz[3 * tri[i] + d],
          v = xyz[3 * tri[i + 1] + d],
          w = xyz[3 * tri[i + 2] + d]
        return [
          Math.ceil((Math.min(u, v, w) - low[d]) / step - 0.5),
          Math.floor((Math.max(u, v, w) - low[d]) / step - 0.5),
        ]
      }
      const [x0, x1] = bounds(0),
        [y0, y1] = bounds(1)
      for (let x = x0; x <= x1; x++)
        for (let y = y0; y <= y1; y++) {
          if (++work > 2000000) return
          const key = 100 * x + y
          if (seen.has(key)) continue
          const p: Point = [low[0] + (x + 0.5) * step, low[1] + (y + 0.5) * step]
          const w = weights(i, p)
          if (!w || Math.min(...w) < -1e-9) continue
          seen.add(key)
          const [vx, vy] = vector({ p, w, i })
          if (Math.hypot(vx, vy) < 0.03 * peak) continue
          const dx = (0.42 * step * vx) / peak,
            dy = (0.42 * step * vy) / peak
          const end: Point = [p[0] + dx, p[1] + dy]
          sample(i, w)
          line([p[0] - dx, p[1] - dy], end)
          tip(end, 0.62 * dx, 0.62 * dy)
          count++
        }
    }
    return finish(count)
  }

  // The k-th neighbour is opposite vertex k. Edges on walls and holes have
  // no neighbour. Never jump to a nearby cell in a different channel.
  const countNodes = xyz.length / 3
  const neighbours = new Int32Array(tri.length).fill(-1)
  const owners = new Map<number, number>()
  const pieces: Section[] = []
  for (let i = 0; i < tri.length; i += 3) {
    const ends: number[] = []
    for (let k = 0; k < 3; k++) {
      const u = tri[i + ((k + 1) % 3)],
        v = tri[i + ((k + 2) % 3)]
      const key = Math.min(u, v) * countNodes + Math.max(u, v)
      const j = owners.get(key)
      if (j === undefined) owners.set(key, i + k)
      else {
        if (neighbours[j] !== -1) return
        neighbours[i + k] = j - (j % 3)
        neighbours[j] = i
      }
      const a = xyz[3 * u + axis],
        b = xyz[3 * v + axis]
      if (a <= plane === b <= plane) continue
      const d = 1 - axis,
        t = (plane - a) / (b - a)
      ends.push((1 - t) * xyz[3 * u + d] + t * xyz[3 * v + d])
    }
    if (ends.length === 2 && ends[0] !== ends[1])
      pieces.push({ i, start: Math.min(...ends), end: Math.max(...ends) })
  }
  pieces.sort((a, b) => a.start - b.start)
  const width = pieces.reduce((sum, s) => sum + s.end - s.start, 0)
  const step = span / 650

  function walk(from: Position, p: Point): Position | undefined {
    let i = from.i,
      fraction = 0
    for (let hop = 0; hop < 32; hop++) {
      const end = weights(i, p)
      if (!end) return
      if (Math.min(...end) >= -1e-9) return { p, i, w: end }
      const start = weights(i, from.p)
      if (!start) return
      let exit = -1,
        earliest = Infinity
      for (let j = 0; j < 3; j++) {
        if (end[j] >= -1e-9 || start[j] <= end[j]) continue
        const f = start[j] / (start[j] - end[j])
        if (f >= fraction - 1e-9 && f < earliest) {
          exit = j
          earliest = f
        }
      }
      if (exit < 0 || neighbours[i + exit] < 0) return
      i = neighbours[i + exit]
      fraction = earliest
    }
  }
  function advance(from: Position, at: Position, length: number) {
    const [u, v] = vector(at),
      speed = Math.hypot(u, v)
    if (!(speed > peak * 1e-7)) return
    return walk(from, [from.p[0] + length * (u / speed), from.p[1] + length * (v / speed)])
  }
  function trace(seed: Position, sign: number, seedIndex: number) {
    let current = seed
    for (let j = 0; j < 1300; j++) {
      const mid = advance(current, current, (sign * step) / 2)
      if (!mid) break
      const next = advance(current, mid, sign * step)
      if (!next) break
      // Normalizing the vector erases its speed near a stagnation point.
      // Stop before a step would cross a reversal or bounce back and forth.
      const dx = sign * (next.p[0] - current.p[0]), dy = sign * (next.p[1] - current.p[1])
      const [ux, uy] = vector(current), [vx, vy] = vector(next)
      if (ux * dx + uy * dy <= 0 || vx * dx + vy * dy <= 0) break
      sample(mid.i, mid.w)
      line(current.p, next.p)
      if (j % 150 === 44 + (seedIndex % 3) * 24)
        tip(next.p, sign * 6 * (next.p[0] - current.p[0]), sign * 6 * (next.p[1] - current.p[1]))
      if (j > 12 && Math.hypot(next.p[0] - seed.p[0], next.p[1] - seed.p[1]) < step) break
      current = next
    }
  }
  let count = 0
  for (let k = 0; k < density && width > 0; k++) {
    let offset = ((k + 0.5) * width) / density
    for (const s of pieces) {
      if (offset > s.end - s.start) {
        offset -= s.end - s.start
        continue
      }
      const p: Point = axis === 0 ? [plane, s.start + offset] : [s.start + offset, plane]
      const w = weights(s.i, p)
      if (!w || Math.min(...w) < -1e-8) break
      const before = output.length
      trace({ p, w, i: s.i }, 1, k)
      trace({ p, w, i: s.i }, -1, k)
      if (output.length > before) count++
      break
    }
  }
  return finish(count)
}

// Project a world axis onto the section, then complete a right-handed frame.
// Keep axis-aligned cuts easy to read (XY, YZ, ZX for +Z, +X, +Y normals).
export function sectionBasis(normal: number[]) {
  const length = Math.hypot(...normal)
  if (!Number.isFinite(length) || length < 1e-12) throw Error('Invalid section normal')
  const n = normal.map(x => x / length)
  const a = n.map(Math.abs)
  const i = (a.indexOf(Math.max(...a)) + 1) % 3
  const b = n.map((v, k) => Number(k === i) - n[i] * v)
  const u = b.map(x => x / Math.hypot(...b))
  const v = n.map((_, k) => n[(k + 1) % 3] * u[(k + 2) % 3] - n[(k + 2) % 3] * u[(k + 1) % 3])
  return { n, u, v }
}

// A constant-coordinate seed line should cross the dominant flow. Integrate
// absolute projected components by triangle area so local refinement and
// opposite return passages do not skew or cancel the direction estimate.
export function seedAxis(xyz: Float64Array, tri: Int32Array, velocity: Float64Array, normal?: number[]): 0 | 1 | undefined {
  const basis = normal && sectionBasis(normal)
  const weight = new Float64Array(xyz.length / 3)
  for (let i = 0; i < tri.length; i += 3) {
    const a = 3 * tri[i], b = 3 * tri[i+1], c = 3 * tri[i+2]
    const ux = xyz[b]-xyz[a], uy = xyz[b+1]-xyz[a+1], uz = xyz[b+2]-xyz[a+2]
    const vx = xyz[c]-xyz[a], vy = xyz[c+1]-xyz[a+1], vz = xyz[c+2]-xyz[a+2]
    const area = Math.hypot(uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx)
    for (let k = 0; k < 3; k++) weight[tri[i+k]] += area
  }
  let x = 0, y = 0
  for (let i = 0; i < weight.length; i++) {
    if (!weight[i]) continue
    if (basis) {
      const j = i*3
      const a = velocity[j], b = velocity[j+1], c = velocity[j+2]
      const { u, v } = basis
      x += weight[i] * Math.abs(a*u[0] + b*u[1] + c*u[2])
      y += weight[i] * Math.abs(a*v[0] + b*v[1] + c*v[2])
    } else {
      x += weight[i] * Math.abs(velocity[i*2])
      y += weight[i] * Math.abs(velocity[i*2+1])
    }
  }
  return x > 1.05*y ? 0 : y > 1.05*x ? 1 : undefined
}

export function sectionFlow(xyz: Float64Array, tri: Int32Array, velocity: Float64Array, options: FlowStyle,
  background: Float64Array, normal: number[]) {
  const { n, u, v } = sectionBasis(normal)
  // Contours and the optional exterior wire have separate points after the last triangle.
  const count = 1 + tri.reduce((top, i) => Math.max(top, i), -1)
  if (!count) return
  const local = new Float64Array(3 * count)
  const uv = new Float64Array(2 * count)
  const dot = (a: Float64Array, i: number, b: number[]) => a[i] * b[0] + a[i+1] * b[1] + a[i+2] * b[2]
  const offset = dot(xyz, 0, n)
  for (let j = 0; j < count; j++) {
    const i = 3 * j
    local[i] = dot(xyz, i, u)
    local[i+1] = dot(xyz, i, v)
    const epsilon = 32 * Number.EPSILON * Math.hypot(velocity[i], velocity[i+1], velocity[i+2])
    const x = dot(velocity, i, u), y = dot(velocity, i, v)
    if (Math.hypot(x, y) > epsilon) {
      uv[2*j] = x
      uv[2*j+1] = y
    }
  }
  const result = flowLines(local, tri, uv, options, background)
  if (!result) return
  const points = result.coordinates
  for (let i = 0; i < points.length; i += 3) {
    const x = points[i], y = points[i+1]
    for (let k = 0; k < 3; k++) points[i+k] = x*u[k] + y*v[k] + offset*n[k]
  }
  return result
}
