import type { Info } from './Science'

type Vec3 = [number, number, number]
export type PhysicsSymbol = {
  id: string
  label: string
  family: string
  shape: 'support' | 'roller' | 'symmetry' | 'arrow' | 'temperature' | 'ground' | 'diamond' | 'wall'
  ids: number[]
  vector?: Vec3
  normals?: Record<number, Vec3>
  inward?: boolean
  selected: boolean
}
export const symbolColors: Record<string, [number, number, number]> = {
  Structural: [0.76, 0.27, 0.06],
  Flow: [0.02, 0.38, 0.71],
  Thermal: [0.69, 0.11, 0.26],
  Electrical: [0.45, 0.19, 0.66],
  Optical: [0.58, 0.36, 0.04],
  Support: [0, 0.41, 0.36],
}
type Input = Info['rows'][number]
type SymbolShape = PhysicsSymbol['shape']
type Definition = [string, SymbolShape, string[]?]
const definitions: Record<string, Definition> = {
  'solid.fixed': ['Support', 'support'],
  'solid.roller': ['Support', 'roller'],
  'solid.symmetry': ['Support', 'symmetry'],
  'solid.spring': ['Support', 'diamond'],
  'solid.disp': ['Structural', 'arrow', ['ux', 'uy', 'uz']],
  'solid.bload': ['Structural', 'arrow', ['Fx', 'Fy', 'Fz']],
  'spf.inlet': ['Flow', 'arrow', ['ux', 'uy', 'uz']],
  'spf.outlet': ['Flow', 'diamond'],
  'spf.open': ['Flow', 'diamond'],
  'spf.wall': ['Flow', 'wall'],
  'spf.symmetry': ['Flow', 'symmetry'],
  'ht.temperature': ['Thermal', 'temperature'],
  'ht.heatflux': ['Thermal', 'diamond'],
  'ht.radiation': ['Thermal', 'diamond'],
  'ht.symmetry': ['Thermal', 'symmetry'],
  'ec.ground': ['Electrical', 'ground'],
  'es.ground': ['Electrical', 'ground'],
  'ec.pot': ['Electrical', 'diamond'],
  'es.pot': ['Electrical', 'diamond'],
  'ec.ncd': ['Electrical', 'diamond'],
  'es.scd': ['Electrical', 'diamond'],
  'mf.pot': ['Electrical', 'diamond'],
  'mf.pmc': ['Electrical', 'symmetry'],
  'optics.surfsrc': ['Optical', 'diamond'],
  'optics.finish': ['Optical', 'wall'],
  'optics.detector': ['Optical', 'temperature'],
}

export function assignedSymbols(
  rows: Input[],
  active: string,
  exterior: number[],
  normals: { normal: number[] }[],
): PhysicsSymbol[] {
  const outside = new Set(exterior)
  return rows.flatMap((row) => {
    const definition = definitions[row.kind]
    if (
      !definition ||
      !row.assignment ||
      row.review ||
      row.selection?.level !== 'boundary' ||
      !row.selection.entities.length
    )
      return []
    const [family, shape, axes] = definition
    const fields = row.kind === 'solid.bload' && row.variant === 'total' ? ['Ftx', 'Fty', 'Ftz'] : axes
    const values = fields?.map((key) => {
      const value = row.evaluated?.[key] as { si?: unknown } | undefined
      return typeof value?.si === 'number' ? value.si : row.fields[key] ? NaN : 0
    }) as Vec3 | undefined
    const vector = values && values.every(Number.isFinite) && Math.hypot(...values) ? values : undefined
    const field =
      row.kind === 'solid.bload' && row.variant === 'pressure'
        ? 'p'
        : row.kind === 'spf.inlet' && row.variant === 'normal'
          ? 'U0'
          : row.kind === 'ht.heatflux' && row.variant === 'general'
            ? 'q0'
            : undefined
    const inward = field && (row.evaluated?.[field] as { si?: number } | undefined)?.si
    const perFace: Record<number, Vec3> = {}
    if (typeof inward === 'number' && Number.isFinite(inward) && inward !== 0) {
      for (const face of row.selection.entities) {
        const n = normals[face - 1]?.normal
        if (outside.has(face) && n?.length === 3 && n.every(Number.isFinite) && Math.hypot(...n))
          perFace[face] = n.map((value) => value * -Math.sign(inward)) as Vec3
      }
    }
    const label =
      row.kind === 'solid.bload'
        ? row.variant === 'pressure'
          ? 'Pressure'
          : row.variant === 'total'
            ? 'Total force'
            : 'Surface traction'
        : row.label
    return [
      {
        id: row.node,
        label,
        family,
        shape: Object.keys(perFace).length ? 'arrow' : shape === 'arrow' && !vector ? 'diamond' : shape,
        ids: row.selection.entities,
        vector,
        normals: perFace,
        inward: typeof inward === 'number' && inward > 0,
        selected: active === row.node,
      },
    ]
  })
}

const scale = (v: number[], s: number) => v.map((x) => x * s)
const add = (a: number[], b: number[]) => a.map((x, i) => x + b[i])
const sub = (a: number[], b: number[]) => a.map((x, i) => x - b[i])
const cross = (a: number[], b: number[]) => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
]
const unit = (v: number[]) => scale(v, 1 / Math.hypot(...v))

type Anchor = { point: number[]; x: number[]; y: number[] }
export function symbolAnchors(
  xyz: ArrayLike<number>,
  tri: Int32Array,
  faces: Int32Array,
  wanted: Set<number>,
  count: number,
) {
  // Pick points on the actual tessellated face. A face centroid can lie in a hole.
  const blocks = new Map<number, Map<string, Anchor>>()
  const totals = new Map<number, number>()
  const seen = new Map<number, number>()
  for (const id of faces) if (wanted.has(id)) totals.set(id, (totals.get(id) || 0) + 1)
  for (let i = 0; i < faces.length; i++) {
    const id = faces[i]
    if (!wanted.has(id)) continue
    const rank = seen.get(id) || 0
    seen.set(id, rank + 1)
    if (rank % Math.ceil(totals.get(id)! / 128) !== 0) continue
    const a = [0, 1, 2].map((axis) => xyz[3 * tri[3 * i] + axis])
    const b = [0, 1, 2].map((axis) => xyz[3 * tri[3 * i + 1] + axis])
    const c = [0, 1, 2].map((axis) => xyz[3 * tri[3 * i + 2] + axis])
    const normal = cross(sub(b, a), sub(c, a))
    if (!Math.hypot(...normal)) continue
    const x = unit(sub(b, a))
    const y = unit(cross(normal, x))
    let pool = blocks.get(id)
    if (!pool) blocks.set(id, (pool = new Map()))
    const positions = [scale(add(add(a, b), c), 1 / 3)]
    if (count > 1) positions.push(...[a, b, c].map((p) => scale(add(positions[0], p), 0.5)))
    for (const point of positions) pool.set(point.join(), { point, x, y })
  }
  const anchors = new Map<number, Anchor[]>()
  for (const [id, pool] of blocks) {
    const candidates = [...pool.values()]
    if (!candidates.length) continue
    const center = scale(
      candidates.reduce((sum, item) => add(sum, item.point), [0, 0, 0]),
      1 / candidates.length,
    )
    const distance = (a: number[], b: number[]) => Math.hypot(...sub(a, b))
    const start = candidates.reduce((best, item) =>
      distance(item.point, center) < distance(best.point, center) ? item : best,
    )
    const selected = [start]
    const spacing =
      Math.max(...candidates.map((item) => distance(item.point, start.point))) /
      Math.max(2, Math.sqrt(count))
    while (selected.length < count && spacing > 0) {
      const closest = (item: Anchor) =>
        Math.min(...selected.map((each) => distance(item.point, each.point)))
      const best = candidates.reduce((previous, item) =>
        closest(item) > closest(previous) ? item : previous,
      )
      if (closest(best) < spacing) break
      selected.push(best)
    }
    anchors.set(id, selected)
  }
  return anchors
}

const outlines: Record<Exclude<SymbolShape, 'arrow'>, number[][][]> = {
  support: [
    [
      [-0.7, -0.35],
      [0.7, -0.35],
      [0, 0.65],
      [-0.7, -0.35],
    ],
    [
      [-0.75, -0.5],
      [0.75, -0.5],
    ],
    [
      [-0.6, -0.5],
      [-0.8, -0.8],
    ],
    [
      [0, -0.5],
      [-0.2, -0.8],
    ],
    [
      [0.6, -0.5],
      [0.4, -0.8],
    ],
  ],
  roller: [
    [
      [-0.7, -0.3],
      [0.7, -0.3],
      [0, 0.65],
      [-0.7, -0.3],
    ],
    [
      [-0.42, -0.45],
      [-0.2, -0.63],
      [-0.42, -0.79],
      [-0.63, -0.63],
      [-0.42, -0.45],
    ],
    [
      [0.42, -0.45],
      [0.63, -0.63],
      [0.42, -0.79],
      [0.2, -0.63],
      [0.42, -0.45],
    ],
  ],
  symmetry: [
    [
      [-0.7, 0.7],
      [0.7, 0.7],
    ],
    [
      [-0.7, -0.7],
      [0.7, -0.7],
    ],
    [
      [0, -0.7],
      [0, 0.7],
    ],
  ],
  wall: [
    [
      [-0.75, 0],
      [0.75, 0],
    ],
    [
      [-0.5, 0],
      [-0.8, -0.5],
    ],
    [
      [0, 0],
      [-0.3, -0.5],
    ],
    [
      [0.5, 0],
      [0.2, -0.5],
    ],
  ],
  temperature: [
    [
      [0, 0.8],
      [0.25, 0.8],
      [0.25, -0.55],
      [0, -0.8],
      [-0.25, -0.55],
      [0, -0.28],
      [0, 0.8],
    ],
  ],
  ground: [
    [
      [0, 0.8],
      [0, 0.25],
    ],
    [
      [-0.7, 0.25],
      [0.7, 0.25],
    ],
    [
      [-0.45, -0.13],
      [0.45, -0.13],
    ],
    [
      [-0.2, -0.51],
      [0.2, -0.51],
    ],
  ],
  diamond: [
    [
      [0, -0.65],
      [0.65, 0],
      [0, 0.65],
      [-0.65, 0],
      [0, -0.65],
    ],
  ],
}

export function symbolLines(symbol: PhysicsSymbol, face: number, anchor: Anchor, size: number) {
  const { point, x, y } = anchor
  const vector = symbol.vector || symbol.normals?.[face]
  if (symbol.shape === 'arrow' && vector) {
    const direction = unit(vector)
    const tangent = unit(cross(direction, Math.abs(direction[2]) < 0.9 ? [0, 0, 1] : [0, 1, 0]))
    const binormal = cross(direction, tangent)
    // Loads into an exterior face end on that face so the arrow stays visible.
    const inward = symbol.inward && !!symbol.normals?.[face]
    const tip = inward ? point : add(point, scale(direction, size * 2.2))
    const tail = inward ? add(point, scale(direction, -size * 2.2)) : point
    const shoulder = add(tip, scale(direction, -size * 0.7))
    return [
      [tail, tip],
      ...[tangent, binormal].flatMap((axis) =>
        [-1, 1].map((sign) => [tip, add(shoulder, scale(axis, sign * size * 0.38))]),
      ),
    ]
  }
  const paths = outlines[symbol.shape === 'arrow' ? 'diamond' : symbol.shape]
  const position = ([u, v]: number[]) => add(point, add(scale(x, u * size), scale(y, v * size)))
  return paths.flatMap((path) => path.slice(1).map((p, i) => [position(path[i]), position(p)]))
}
