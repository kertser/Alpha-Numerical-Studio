import test from 'node:test'
import assert from 'node:assert/strict'
import { pickPhasor, polarPoints } from './phasorPlot.ts'

const sample = (real, imaginary) => ({complex: {real, imaginary}})
test('complex-plane orientation, linear peak radius and missing frames', () => {
  const {points, limit} = polarPoints([sample(3,4), {}, sample(-3,-4), sample(0,0)], 60, 65, 52)
  assert.equal(limit, 5.2)
  assert.deepEqual(points[0], {x:90,y:25})
  assert.equal(points[1], undefined)
  assert.ok(Math.hypot(points[2].x - 30, points[2].y - 105) < 1e-12)
  assert.deepEqual(points[3], {x:60,y:65})
  assert.equal(pickPhasor(points, 31, 102, 0), 2)
  assert.equal(pickPhasor(points, 11, 32, 0), -1)
})
test('zero response stays at the origin and overlapping samples can be cycled', () => {
  const {points, limit} = polarPoints([sample(0,0), {}, sample(0,0)], 42, 44, 30)
  assert.equal(limit, 0)
  assert.deepEqual(points[2], {x:42,y:44})
  assert.equal(pickPhasor(points, 42, 44, 0), 2)
  assert.equal(pickPhasor(points, 42, 44, 2), 0)
})
