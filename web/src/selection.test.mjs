import { test } from 'node:test'
import assert from 'node:assert/strict'
import { combine, sameBuild, boxHits, fraction, fitParallel, fitScale, projectPoints } from './selection.ts'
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

import { candidates, detailHits, parseIds } from './selection.ts'
test('bounded typed ID sets reject unsupported tokens and missing IDs', () => {
  assert.deepEqual(parseIds('1, 3-4 3', [1, 3, 4]), [1, 3, 4])
  for (const input of ['2', '4-2', '1-999999999', '-3', '0', 'a'])
    assert.throws(() => parseIds(input, [1, 3, 4]))
})
test('through candidates are ordered front to back and grouped by native face', () => {
  const xyz = Float64Array.from([-1, -1, 0, 1, -1, 0, 0, 1, 0, -1, -1, 1, 1, -1, 1, 0, 1, 1])
  for (const parallel of [true, false]) {
    const camera = { position: [0, 0, 2], target: [0, 0, 0], up: [0, 1, 0], scale: 2, angle: 90, parallel }
    const uv = projectPoints(xyz, camera, 1)
    assert.deepEqual(
      candidates(uv, xyz, [0, 1, 2, 3, 4, 5, 3, 4, 5], [7, 43, 43], camera, [0.5, 0.5]),
      [43, 7],
    )
  }
})
test('a projected edge or vertex returns its own ID, including crossing box selection', () => {
  const uv = Float64Array.from([0, 0, 0.5, 0.5, 1, 1])
  const hits = (points, q) => detailHits(uv, [0, 1, 1, 2], [4, 4], 3, points, q, 600, 600)
  assert.deepEqual(hits(true, { point: [0.5, 0.503] }), [2])
  assert.deepEqual(hits(false, { point: [0.25, 0.25] }), [4])
  assert.deepEqual(hits(false, { box: [0.3, 0.2, 0.2, 0.3] }), [4])
  assert.deepEqual(hits(false, { box: [0.2, 0.2, 0.3, 0.3] }), [])
  assert.deepEqual(hits(false, { box: [0.3, 0.6, 0.2, 0.7] }), [])
})

test('crossing a projected segment requires touching the line', () => {
  const uv = new Float64Array([0, 0, 1, 1])
  const hit = (box) => boxHits(uv, new Int32Array([0, 1, 1]), new Int32Array([8]), box)
  assert.deepEqual(hit([0.9, 0.1, 0.7, 0.2]), [])
  assert.deepEqual(hit([0.6, 0.4, 0.45, 0.55]), [8])
})

test('a window must contain all faces and all bodies in a compound', async () => {
  const { collectGroups } = await import('./selection.ts')
  const domains = [
    { number: 1, down: [1, 2, 3] },
    { number: 2, down: [3, 4, 5] },
  ]
  const objects = [{ number: 1, down: [1, 2] }]
  assert.deepEqual(collectGroups([5, 4, 3], domains, false), [2, 1])
  assert.deepEqual(collectGroups([5, 4, 3], domains, true), [2])
  assert.deepEqual(collectGroups([2], objects, true), [])
  assert.deepEqual(collectGroups([2, 1], objects, true), [1])
})

test('orthographic fit recentres offset and oblique parts within the projected canvas', () => {
  const camera = { position: [4, 3, 9], target: [1, 2, 3], up: [0, 1, 0], angle: 30, scale: 10, parallel: true }
  const xyz = Float64Array.from([0,0,0, 0,0.02,0, 1,0,0.1, 1,0.02,0.1])
  for (const aspect of [0.6, 1, 4]) {
    const fit = fitParallel(xyz, camera, aspect)
    const restored = fitParallel(xyz, camera, 2)
    assert.equal(fitScale(restored.fitSpan, aspect), fit.scale)
    const uv = projectPoints(xyz, fit, aspect)
    for (const axis of [0, 1]) {
      const coords = uv.filter((_, i) => i % 2 === axis)
      assert.ok(Math.abs(Math.min(...coords) + Math.max(...coords) - 1) < 1e-10)
      assert.ok(Math.min(...coords) > 0.08)
    }
    assert.ok(Math.max(...uv) > 0.85)
  }
  assert.equal(fitParallel(xyz, { ...camera, parallel: false }, 1), undefined)
  assert.equal(fitParallel(Float64Array.of(1, 1, 1), camera, 1), undefined)
})

import { sampleSurface } from './selection.ts'
test('surface samples use the visible triangle and perspective-correct world weights', () => {
  const xyz = new Float64Array([-4,-4,-4, 4,-4,-4, 0,4,-4, -1,-1,0, 2,-2,-1, 0,4,-3])
  const camera = {position:[0,0,1], target:[0,0,0], up:[0,1,0], scale:4, angle:90, parallel:true}
  const probe = point => sampleSurface(xyz, new Int32Array([0,1,2,3,4,5]), new Int32Array([9,9]),
    new Float64Array([70,70,70, 1,2,4]), camera, 1, point)
  assert.equal(probe([0,0]), undefined)
  assert.ok(Math.abs(probe([0.5+1/24,0.5-1/24]).value - 7/3) < 1e-10)
  camera.parallel = false
  const hit = probe([0.5,2/3])
  assert.ok(Math.abs(hit.value - 12/7) < 1e-10)
  assert.ok(hit.xyz_m.every((v,i) => Math.abs(v - [0,-4/7,-5/7][i]) < 1e-10))
})

test('manually scaled and legacy cameras have no automatic resize', () => {
  for (const span of [undefined, null, [1], [1, NaN], [-1, 0], [0,0], [0,Infinity]]) {
    assert.equal(fitScale(span, 1), undefined)
  }
})
