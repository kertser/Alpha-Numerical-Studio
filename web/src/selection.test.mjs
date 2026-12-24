import { test } from 'node:test'
import assert from 'node:assert/strict'
import { combine, sameBuild, boxHits, fraction, projectPoints } from './selection.ts'
test('selection algebra and stale topology', () => {
  assert.deepEqual(combine([7], [14, 7], 'add'), [7, 14])
  assert.deepEqual(combine([7], [14, 14, 7], 'toggle'), [14])
  assert.deepEqual(combine([7], [14, 43], 'replace'), [14, 43])
  const ref = { build: 'b', project: 'p', component: 'c', revision: 1, topology: 'mesh' }
  assert.ok(sameBuild(ref, { ...ref }))
  for (const k of Object.keys(ref)) assert.equal(sameBuild(ref, { ...ref, [k]: null }), false)
})
test('window contains entire boundary, crossing requires actual triangle intersection', () => {
  const uv = new Float64Array([0, 0, 1, 0, 0, 1, 2, 0, 3, 0, 2, 1])
  const pick = (box, faces = [7, 14]) =>
    boxHits(uv, new Int32Array([0, 1, 2, 3, 4, 5]), new Int32Array(faces), box)
  assert.deepEqual(pick([0, 0, 1, 1]), [7])
  assert.deepEqual(pick([0, 0, 1, 1], [7, 7]), [])
  assert.deepEqual(pick([0.8, 0.1, 0.2, 0.2], [7, 7]), [7])
  assert.deepEqual(pick([0.95, 0.8, 0.8, 0.95]), [])
  assert.deepEqual(pick([0.9, 0.01, 0.8, 0.03]), [7])
  assert.deepEqual(pick([3, 1, 0, 0]), [7, 14])
})
test('top-left CSS coordinates agree at both scales and in perspective', () => {
  const camera = {
    position: [0, 0, 1],
    target: [0, 0, 0],
    up: [0, 1, 0],
    scale: 1,
    angle: 90,
    parallel: true,
  }
  const p = new Float64Array([1, 0.5, 0])
  for (const dpr of [1, 2]) {
    camera.parallel = true
    const uv = fraction(350, 150, { left: 50, top: 100, width: 400, height: 200 })
    assert.deepEqual([...projectPoints(p, camera, (400 * dpr) / (200 * dpr))], uv)
    camera.parallel = false
    assert.ok(projectPoints(p, camera, 2).every((x, i) => Math.abs(uv[i] - x) < 1e-9))
  }
})
