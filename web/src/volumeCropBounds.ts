import type { VolumeCropBounds, VolumeGrid } from './scene'

export function validVolumeCrop(value: unknown): value is VolumeCropBounds {
  return Array.isArray(value) && value.length === 6 &&
    value.every(n => Number.isFinite(n) && Math.abs(n) <= 1e9) &&
    [0, 2, 4].every(i => value[i] < value[i + 1])
}

export function volumeBounds(grid: VolumeGrid) {
  return grid.origin.flatMap((start, axis) => [start, start + (grid.dimensions[axis] - 1)*grid.spacing[axis]])
}

export function overlapsVolume(crop: number[], grid: VolumeGrid) {
  const bounds = volumeBounds(grid)
  return [0, 2, 4].every(i => Math.max(crop[i], bounds[i]) < Math.min(crop[i + 1], bounds[i + 1]))
}
