export type ExposureStats = {
  mean: number
  mean_optical_se: number
  median: number
  bin_edges: number[]
  frequency: number[]
  histogram_cdf: number[]
}

export type Volume = {
  duration_s?: number
  distribution?: ExposureStats
  origin_m: number[]
  spacing_m: number[]
  shape: number[]
  mean: number[]
  standard_error: number[]
  integral_se?: { total: number; slices: number[][] } | null
  quantity: 'fluence_rate' | 'absorbed_power_density'
  band: number | null
}

export type ChemicalVolume = Omit<Volume, 'quantity' | 'band'> & {
  quantity: 'photochemical_amount_density'
  duration_s: number
  yield_hash: string
  share_hash: string
  band: null
}

export type DomainOpticalView = {
  open?: boolean
  domain?: number
  absorption?: boolean
  band?: number
}

export type OpticalView = {
  duration_s?: number
  threshold?: number
  appearance?: import('./resultView').ResultAppearance
  detectorAppearance?: import('./resultView').ResultAppearance
  surface?: import('./scene').OpticalMap['quantity']
  history?: number | null
  sample?: number
  rayDistance?: 'optical'
  paths?: { open: boolean; band: number | null; page: number }
  detector?: number
  medium?: DomainOpticalView
  profileAxis?: number
  normal: number
  voxel: number[]
  quantity: Volume['quantity']
  band: number | null
}

export type SectionView = Pick<OpticalView, 'normal' | 'voxel' | 'profileAxis'>

export function sectionView(raw?: SectionView): SectionView | undefined {
  if (!raw || ![0, 1, 2].includes(raw.normal) || !Array.isArray(raw.voxel)
      || raw.voxel.length > 3 || !raw.voxel.every(i => Number.isInteger(i) && i >= 0 && i < 128)
      || (raw.profileAxis !== undefined && ![0, 1, 2].includes(raw.profileAxis))) return
  return { normal: raw.normal, voxel: raw.voxel, profileAxis: raw.profileAxis }
}

export const initialOpticalView: OpticalView = {
  normal: 2,
  voxel: [],
  quantity: 'fluence_rate',
  band: null,
}

export const rayEvents = ['Launch', 'Mesh cell crossing', 'Refraction', 'Mirror reflection', 'Fresnel reflection',
  'Total internal reflection', 'Diffuse reflection', 'Coating reflection', 'ABg reflection', 'ABg transmission',
  'Volume scattering', 'Entry from exterior', 'Exit into exterior', 'Surface absorption', 'Volume extinction',
  'Escape', 'Numerical loss', 'Interface transmission'] as const

export type RayInteraction = { opticalPath: number; event: number; entity: number }
export const rayDomainEvent = (event: number) => event === 10 || event === 14 || event === 16

export function restoreOpticalView(input: OpticalView | undefined, bands: number, detectors = 0): OpticalView {
  if (
    !input ||
    ![0, 1, 2].includes(input.normal) ||
    !Array.isArray(input.voxel) ||
    !['fluence_rate', 'absorbed_power_density'].includes(input.quantity) ||
    !(input.band === null || (Number.isInteger(input.band) && input.band >= 0 && input.band < bands))
  ) {
    return initialOpticalView
  }
  if (input.duration_s !== undefined && !(Number.isFinite(input.duration_s) && input.duration_s > 0 && input.duration_s <= 1e12))
    input = { ...input, duration_s: undefined }
  if (input.threshold !== undefined && (!input.duration_s || !Number.isFinite(input.threshold) || input.threshold < 0))
    input = { ...input, threshold: undefined }
  if (input.paths && (typeof input.paths.open !== 'boolean' || !Number.isInteger(input.paths.page) ||
    input.paths.page < 0 || input.paths.page > 312 || (input.paths.band !== null &&
      (!Number.isInteger(input.paths.band) || input.paths.band < 0 || input.paths.band >= bands))))
    input = { ...input, paths: undefined }
  if ((input.surface !== undefined && !['incident', 'escaped', 'absorbed', 'detector'].includes(input.surface)) ||
    (input.surface === 'detector' && !detectors) ||
    (input.sample !== undefined && (!Number.isSafeInteger(input.sample) || input.sample < 0)) ||
    (input.history != null && (!Number.isSafeInteger(input.history) || input.history < 0))) {
    return { ...input, surface: undefined, history: null, sample: 0, detector: undefined }
  }
  if (input.detector !== undefined &&
      (!Number.isInteger(input.detector) || input.detector < 0 || input.detector >= detectors)) {
    return { ...input, detector: undefined }
  }
  return input
}

export function relativePower(detected: number, emitted: number): number | null {
  const ratio = detected / emitted
  return emitted > 0 && Number.isFinite(ratio) ? ratio : null
}

export function gridSlice(grid: Volume | ChemicalVolume, view: OpticalView) {
  const { shape, origin_m, spacing_m } = grid
  const n = view.normal
  const [u, v] = [
    [1, 2],
    [0, 2],
    [0, 1],
  ][n]
  const point = shape.map((length, i) => {
    const index = view.voxel[i]
    return Number.isInteger(index) && index >= 0 && index < length ? index : Math.floor(length / 2)
  })
  function locate(column: number, row: number) {
    const xyz = [...point]
    xyz[u] = column
    xyz[v] = shape[v] - 1 - row
    return xyz
  }
  const index = ([x, y, z]: number[]) => (x * shape[1] + y) * shape[2] + z
  const centre = (xyz: number[]) => xyz.map((value, i) => origin_m[i] + (value + 0.5) * spacing_m[i])
  return {
    n,
    u,
    v,
    point,
    index,
    centre,
    locate,
    cols: shape[u],
    rows: shape[v],
    width: shape[u] * spacing_m[u],
    height: shape[v] * spacing_m[v],
  }
}

// The native estimator stores averages over entire voxels, including any void.
// Only the volumetric absorption tally has units of power after integration.
export function opticalProfile(grid: Volume | ChemicalVolume, view: OpticalView) {
  const slice = gridSlice(grid, view)
  const axis = [0, 1, 2].find(i => i === view.profileAxis && grid.shape[i] > 1)
    ?? grid.shape.findIndex(count => count > 1)
  if (axis < 0) return
  const samples = Array.from({ length: grid.shape[axis] }, (_, i) => {
    const voxel = [...slice.point]
    voxel[axis] = i
    const at = slice.index(voxel)
    const xyz = slice.centre(voxel)
    return { coordinate: xyz[axis], xyz, value: grid.mean[at], error: grid.standard_error[at] }
  })
  return { axis, samples, active: slice.point[axis] }
}

export function integrateVoxels(grid: Volume | ChemicalVolume, view: OpticalView) {
  if (grid.quantity === 'fluence_rate') return
  const { n, point, rows, cols, locate, index } = gridSlice(grid, view)
  const dV = grid.spacing_m.reduce((product, length) => product * length, 1)
  let sum = 0
  for (let i = 0; i < cols; i++)
    for (let j = 0; j < rows; j++) sum += grid.mean[index(locate(i, j))]
  return {
    error: grid.integral_se && {
      voxel: grid.standard_error[index(point)] * dV,
      slab: grid.integral_se.slices[n][point[n]],
      total: grid.integral_se.total,
    },
    thickness: grid.spacing_m[n],
    voxel: grid.mean[index(point)] * dV,
    slab: sum * dV,
    total: grid.mean.reduce((a, b) => a + b, 0) * dV,
  }
}

export type BoundaryPower = { id: number; area: number; power: number }

// The independent optical mesh repeats each scalar on the three corners
// of its facet. Integrate using true 3D area, including disjoint patches.
export function boundaryPower(xyz: Float64Array, flux: Float64Array, tri: Int32Array, ids: Int32Array) {
  const totals = new Map<number, BoundaryPower>()
  ids.forEach((id, i) => {
    const a = 3 * tri[3 * i], b = 3 * tri[3 * i + 1], c = 3 * tri[3 * i + 2]
    const x = xyz[b] - xyz[a], y = xyz[b + 1] - xyz[a + 1], z = xyz[b + 2] - xyz[a + 2]
    const u = xyz[c] - xyz[a], v = xyz[c + 1] - xyz[a + 1], w = xyz[c + 2] - xyz[a + 2]
    const area = Math.hypot(y * w - z * v, z * u - x * w, x * v - y * u) / 2
    const value = flux[a / 3]
    if (!Number.isFinite(area) || area <= 0 || value !== flux[b / 3] || value !== flux[c / 3])
      throw Error('Invalid optical triangle')
    const row = totals.get(id) ?? { id, area: 0, power: 0 }
    row.area += area
    row.power += area * value
    totals.set(id, row)
  })
  return Array.from(totals.values()).sort((a, b) => a.id - b.id)
}

// Geometric quantities use the saved coordinates and packet power.
// Native interactions and optical length travel in the separate event columns.
export function rayProfile(ray: number[][]) {
  let distance = 0
  const rows = ray.map((p, i) => {
    const delta = i ? p.slice(0, 3).map((x, k) => x - ray[i - 1][k]) : []
    const length = Math.hypot(...delta)
    distance += length
    const direction = length ? delta.map(x => x / length) : null
    const ratio = i && ray[i - 1][3] > 0 ? p[3] / ray[i - 1][3] : null
    return { distance, length, direction, ratio, power: p[3] }
  })
  return rows.map((row, i) => {
    const a = row.direction, b = rows[i + 1]?.direction
    // Half-angle formula stays accurate close to zero and 180 degrees.
    const turn = a && b ? 360 / Math.PI * Math.atan2(
      Math.hypot(...a.map((v, k) => v - b[k])), Math.hypot(...a.map((v, k) => v + b[k]))
    ) : null
    return { ...row, turn }
  })
}


// Every measurement voxel has the same volume. Count raw means directly,
// including ties at the cutoff, independently of the histogram bin edges.
export function coverage(grid: Volume, view: OpticalView, threshold: number) {
  const slice = gridSlice(grid, view)
  let all = 0, layer = 0
  const stride = grid.shape.slice(slice.n + 1).reduce((a, b) => a * b, 1)
  grid.mean.forEach((value, i) => {
    if (value < threshold) return
    all++
    if (Math.floor(i / stride) % grid.shape[slice.n] === slice.point[slice.n]) layer++
  })
  return { total: all / grid.mean.length, slice: layer / (slice.cols * slice.rows) }
}
