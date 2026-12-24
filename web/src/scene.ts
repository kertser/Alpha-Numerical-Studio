import type { Entity, Source } from '../../experiments/p2/contracts'

export type Geometry = {
  project: string
  revision: number
  build: string
  component: string
  topology: string
  domains: number
  boundaries: number
  terminals: { ref: Entity; bounds_m: number[] }[]
}
export type Layer = {
  project: string
  revision: number
  run: string | null
  artifact: string | null
  source: Source | null
}
export type Manifest = Geometry &
  Layer & {
    version: number
    points: number
    triangles: number
    lines: number
    hash: string
    world: string
    signatures: Record<number, string>
    owners: Record<number, string | null>
    representation: string
  }
export type Camera = {
  position: number[]
  target: number[]
  up: number[]
  scale: number
  angle: number
  parallel: boolean
}
export type Style = {
  mode: 'Surface' | 'Mesh' | 'Wire' | 'Temperature'
  visible: boolean
  edges: boolean
  axes: boolean
}
export type Gesture = {
  orbit?: number[]
  pan?: number[]
  zoom?: number
  orient?: string
  project?: boolean
  epoch?: number
  query?: import('./selection').Query
  snapshot?: boolean
  restore?: Camera
}
export type Frame = {
  camera: Camera
  axis: number[][]
  disk: number[][]
  heap: number
  gl: string
  driver: string
  vendor: string
  initMs: number
  window: string
  ms: number
  png?: Blob
  pixels: number[]
  draws: number
}
export type Filter = {
  op: 'slice' | 'isosurface' | 'probe'
  source: Source
  parameters: Record<string, number>
  sequence: number
}
export interface Renderer {
  load(raw: ArrayBuffer, layer: Layer): void
  gesture(action: Gesture): void
  display(style: Style, faces: number[]): void
  dispose(): void
}

export async function readScene(raw: ArrayBuffer, expected: Layer) {
  const size = new DataView(raw).getUint32(0, true)
  if (size > 32768 || raw.byteLength > 17 * 1024 * 1024) throw Error('Scene exceeds display budget')
  const m: Manifest = JSON.parse(new TextDecoder().decode(new Uint8Array(raw, 4, size)))
  const { points: n, triangles: c, lines: l, source: s } = m
  if (
    m.version !== 1 ||
    m.world !== 'm' ||
    m.project !== expected.project ||
    m.revision !== expected.revision ||
    m.run !== expected.run ||
    m.artifact !== expected.artifact ||
    !!s !== !!expected.source ||
    ![n, c, l].every((v) => Number.isSafeInteger(v) && v > 0 && v <= 750000)
  )
    throw Error('Scene identity mismatch')
  if (
    s &&
    (s.run !== m.run ||
      s.artifact !== m.artifact ||
      s.project !== m.project ||
      s.revision !== m.revision ||
      s.attempt !== expected.source?.attempt ||
      s.input_hash !== expected.source?.input_hash ||
      s.study !== expected.source?.study ||
      s.mesh_hash !== expected.source?.mesh_hash ||
      s.field_hash !== expected.source?.field_hash ||
      s.quantity.field !== 'T' ||
      s.quantity.unit !== 'K' ||
      s.quantity.frame !== 0 ||
      s.quantity.components !== 1 ||
      s.quantity.study !== 'stationary' ||
      s.quantity.selection !== 'all domains' ||
      s.quantity.step !== 0 ||
      s.quantity.association !== 'point' ||
      s.quantity.dtype !== 'float64' ||
      s.quantity.configuration !== 'undeformed')
  )
    throw Error('Field source mismatch')
  const data = raw.slice(4 + size)
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', data)), (x) =>
    x.toString(16).padStart(2, '0'),
  ).join('')
  if (hash !== m.hash || data.byteLength !== (s ? 32 : 24) * n + 16 * c + 8 * l)
    throw Error('Damaged display data')
  const xyz = new Float64Array(data, 0, n * 3),
    temp = s ? new Float64Array(data, 24 * n, n) : null
  const offset = (s ? 32 : 24) * n
  const tri = new Int32Array(data, offset, 3 * c),
    faces = new Int32Array(data, offset + c * 12, c),
    lines = new Int32Array(data, offset + c * 16, l * 2)
  if (
    !xyz.every(Number.isFinite) ||
    (temp && !temp.every(Number.isFinite)) ||
    !tri.every((i) => i >= 0 && i < n) ||
    !lines.every((i) => i >= 0 && i < n) ||
    !faces.every((i) => i > 0 && Object.hasOwn(m.owners, i) && /^[0-9a-f]{64}$/.test(m.signatures[i]))
  )
    throw Error('Invalid connectivity or values')
  for (const { ref } of m.terminals) {
    if (
      ref.signature !== m.signatures[ref.number] ||
      ref.owner !== m.owners[ref.number] ||
      ref.topology !== m.topology ||
      ref.build !== m.build ||
      ref.revision !== m.revision ||
      ref.project !== m.project ||
      ref.component !== m.component
    )
      throw Error('Terminal identity mismatch')
  }
  return { m, xyz, temp, tri, faces, lines }
}
// Linear interpolation of the same palette stops in the legend and lookup table.
export const palette = [
  '#352a87',
  '#2155a8',
  '#1487b9',
  '#16b2ad',
  '#76cd83',
  '#d6df55',
  '#ffbc38',
  '#f57024',
  '#b92435',
]
