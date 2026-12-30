import type { ProfileAnalysis } from '../../experiments/p2/contracts'

type Point = [number, number, number]
export type FieldBounds = [Point, Point]

// Editable starting coordinates only. Sampling still checks the native elements,
// including holes, nonconvex bodies and domains excluded from a field.
export function profileLocation([low, high]: FieldBounds, shape: 'line' | 'arc'):
  Pick<ProfileAnalysis, 'start_m' | 'end_m' | 'count' | 'arc'> | undefined {
  const span = high.map((v, i) => v - low[i])
  const axes = [0, 1, 2].sort((a, b) => span[b] - span[a])
  const centre = low.map((v, i) => v + span[i] / 2) as Point
  if (!centre.every(Number.isFinite) || !span.every(s => s >= 0)) return
  const [long, short, normal] = axes
  if (!span[long]) return
  if (shape === 'line') {
    const start: Point = [...centre], end: Point = [...centre]
    start[long] = low[long]
    end[long] = high[long]
    return { start_m: start, end_m: end, count: 65 }
  }
  if (!span[short]) return
  const plane = (['yz', 'zx', 'xy'] as const)[normal]
  return { start_m: centre, arc: { plane, radius_m: span[short]/4, start_deg: 0, stop_deg: 360, plot: 'polar' }, count: 181 }
}
