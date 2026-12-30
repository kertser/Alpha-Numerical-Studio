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

export function restoreOpticalView(input: OpticalView | undefined, bands: number): OpticalView {
  if (
    !input ||
    ![0, 1, 2].includes(input.normal) ||
    !Array.isArray(input.voxel) ||
    !['fluence_rate', 'absorbed_power_density'].includes(input.quantity) ||
    !(input.band === null || (Number.isInteger(input.band) && input.band >= 0 && input.band < bands))
  ) {
    return initialOpticalView
  }
  return input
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
