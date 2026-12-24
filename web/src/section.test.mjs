import { test } from 'node:test'
import assert from 'node:assert/strict'
import { clippedCells, projectPoints, candidates } from './selection.ts'
const xyz = Float64Array.of(-1, -1, 1, 1, -1, 1, 0, 1, 1, -1, -1, -1, 1, -1, -1, 0, 1, -1)
const tri = Int32Array.of(0, 1, 2, 3, 4, 5),
  ids = Int32Array.of(11, 8)
const plane = { normal: [0, 0, 1], offset: 0, flip: true, guide: false }
test('only retained native identities remain clickable across section and inversion', () => {
  for (const parallel of [true, false]) {
    const camera = { position: [0, 0, 4], target: [0, 0, 0], up: [0, 1, 0], scale: 2, angle: 30, parallel }
    const probe = (p) => candidates(projectPoints(xyz, camera, 1), xyz, tri, ids, camera, [0.5, 0.5], p)
    assert.deepEqual(probe(), [11, 8])
    assert.deepEqual(probe(plane), [8])
    assert.deepEqual(probe({ ...plane, flip: false }), [11])
  }
})
test('clip curves and crossing faces without capping or minting entity numbers', () => {
  const p = { ...plane, normal: [1, 0, 0], offset: 0.4 }
  const clipped = clippedCells(xyz, tri, ids, 3, p)
  assert.deepEqual([...clipped.ids], [11, 11, 8, 8])
  for (const v of clipped.cells) assert.ok(clipped.xyz[3 * v] <= 0.4000000001)
  const edges = clippedCells(xyz, Int32Array.of(0, 1, 1, 4), Int32Array.of(4, 5), 2, p)
  assert.deepEqual([...edges.ids], [4])
  assert.ok(Math.abs(edges.xyz[edges.cells[1] * 3] - 0.4) < 1e-10)
})
