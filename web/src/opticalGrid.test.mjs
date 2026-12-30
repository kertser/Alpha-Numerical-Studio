import { test } from 'node:test'
import assert from 'node:assert/strict'
import { gridSlice, initialOpticalView, restoreOpticalView } from './opticalGrid.ts'

test('orthogonal optical slices preserve the native voxel and C-order values', () => {
  const grid = { shape: [2, 3, 4], spacing_m: [0.1, 0.2, 0.4], origin_m: [-1, 0, 2] }
  for (const normal of [0, 1, 2]) {
    const s = gridSlice(grid, { ...initialOpticalView, normal, voxel: [1, 0, 2] })
    assert.deepEqual(s.locate(s.point[s.u], s.rows - s.point[s.v] - 1), [1, 0, 2])
    assert.equal(s.index(s.point), 14)
    assert.equal(s.locate(0, 0)[s.v], s.rows - 1)
    assert.deepEqual(s.centre(s.point), [-0.85, 0.1, 3])
  }
  assert.equal(restoreOpticalView({ ...initialOpticalView, band: 2 }, 2).band, null)
  assert.equal(restoreOpticalView({ ...initialOpticalView, normal: -1 }, 2).normal, 2)
})
