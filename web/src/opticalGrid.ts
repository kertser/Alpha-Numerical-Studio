export type Volume = {
  origin_m: number[]
  spacing_m: number[]
  shape: number[]
  mean: number[]
  standard_error: number[]
  quantity: 'fluence_rate' | 'absorbed_power_density'
  band: number | null
}

export type OpticalView = {
  detector?: number
  profileAxis?: number
  normal: number
  voxel: number[]
  quantity: Volume['quantity']
  band: number | null
}

export const initialOpticalView: OpticalView = {
  normal: 2,
  voxel: [],
  quantity: 'fluence_rate',
  band: null,
}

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

export function gridSlice(grid: Volume, view: OpticalView) {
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
export function opticalProfile(grid: Volume, view: OpticalView) {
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

export function opticalPower(grid: Volume, view: OpticalView) {
  if (grid.quantity !== 'absorbed_power_density') return
  const { n, point, rows, cols, locate, index } = gridSlice(grid, view)
  const dV = grid.spacing_m.reduce((product, length) => product * length, 1)
  let sum = 0
  for (let i = 0; i < cols; i++)
    for (let j = 0; j < rows; j++) sum += grid.mean[index(locate(i, j))]
  return {
    thickness: grid.spacing_m[n],
    voxel: grid.mean[index(point)] * dV,
    slab: sum * dV,
    total: grid.mean.reduce((a, b) => a + b, 0) * dV,
  }
}
