// The displayed surface is linear on each rendered triangle. Never bridge
// holes, weld disconnected domains, or feed display vertices back into probes.
export const intervals = [4, 8, 12, 20] as const
export const maxContourLevels = 19
export function validIntervals(value: unknown): value is (typeof intervals)[number] {
  return intervals.some((n) => value === n)
}

export function validContourLevels(value: unknown): value is [number, ...number[]] {
  return Array.isArray(value) && value.length > 0 && value.length <= maxContourLevels &&
    value.every(Number.isFinite) && new Set(value).size === value.length
}

export function parseContourLevels(text: string) {
  const values = text.split(',').map(part => {
    const token = part.trim()
    return /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(token) ? Number(token) : NaN
  })
  return validContourLevels(values) ? values.sort((a, b) => a - b) : undefined
}

export function isolines(
  xyz: Float64Array,
  triangles: Int32Array,
  values: Float64Array,
  minimum: number,
  maximum: number,
  specification: number | number[],
  budget = 150000,
) {
  const segments: number[] = []
  const levels: number[] = []
  let requested: number[]
  const explicit = validContourLevels(specification)
  if (explicit) {
    requested = [...specification].sort((a, b) => a - b)
  } else if (validIntervals(specification) && minimum < maximum) {
    requested = [...new Set(Array.from({ length: specification - 1 }, (_, i) => {
      const t = (i + 1) / specification
      return minimum * (1 - t) + maximum * t
    }).filter(level => level > minimum && level < maximum))]
  } else {
    return
  }
  for (const level of requested) {
    const start = segments.length
    const exactEdges = new Set<number>()
    for (let i = 0; i < triangles.length; i += 3) {
      const a = triangles[i],
        b = triangles[i + 1],
        c = triangles[i + 2]
      if (explicit) {
        const exactA = values[a] === level, exactB = values[b] === level, exactC = values[c] === level
        if (exactA && exactB && exactC) continue
        if (Number(exactA) + Number(exactB) + Number(exactC) === 2) {
          const first = exactA ? a : b
          const second = exactC ? c : b
          const edge = Math.min(first, second) * values.length + Math.max(first, second)
          if (exactEdges.has(edge)) continue
          if (segments.length >= 6 * budget) return
          exactEdges.add(edge)
          for (const node of [first, second]) {
            for (let d = 0; d < 3; d++) segments.push(xyz[3 * node + d])
          }
          continue
        }
      }
      const lowA = values[a] < level,
        lowB = values[b] < level,
        lowC = values[c] < level
      if (lowA === lowB && lowB === lowC) continue
      // Start at the vertex on its own side of the level. Include exact
      // vertices on the high side, discarding isolated point contacts.
      const origin = lowA === lowB ? c : lowB === lowC ? a : b
      const end1 = origin === a ? b : origin === b ? c : a
      const end2 = origin === a ? c : origin === b ? a : b
      if (values[origin] === level) continue
      if (segments.length >= 6 * budget) return
      cross(origin, end1, level)
      cross(origin, end2, level)
    }
    if (segments.length !== start) levels.push(level)
  }
  return { levels, coordinates: new Float64Array(segments) }

  function cross(i: number, j: number, level: number) {
    const a = values[i],
      b = values[j]
    const f = Number.isFinite(b - a) ? (level - a) / (b - a) : (level / 2 - a / 2) / (b / 2 - a / 2)
    for (let d = 0; d < 3; d++) segments.push((1 - f) * xyz[3 * i + d] + f * xyz[3 * j + d])
  }
}
