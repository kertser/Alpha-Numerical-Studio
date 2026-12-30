import test from 'node:test'
import assert from 'node:assert/strict'
import { isolines } from './isolines.ts'
import { restoreAppearance } from './resultView.ts'

const points = new Float64Array([0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 1, 0])
const cells = new Int32Array([0, 1, 2, 1, 3, 2])
const field = new Float64Array([0, 1, 0, 1])
test('linear x field intersects each triangle separately at the displayed scale', () => {
  const { levels, coordinates } = isolines(points, cells, field, 0, 1, 4)
  assert.deepEqual(levels, [0.25, 0.5, 0.75])
  assert.equal(coordinates.length, 36)
  for (const [i, x] of levels.entries()) {
    const ys = []
    for (let j = 12 * i; j < 12 * (i + 1); j += 3) {
      assert.equal(coordinates[j], x)
      ys.push(coordinates[j + 1])
    }
    assert.deepEqual(ys.sort(), [0, 1 - x, 1 - x, 1])
  }
  assert.deepEqual(isolines(points, cells, field, -1, 1, 4).levels, [0.5])
  assert.equal(isolines(points, cells, field, 0, 1, 4, 5), undefined)
})
test('constant fields and isolated vertex contacts produce no invented curves', () => {
  for (const values of [
    [1, 1, 1, 1],
    [0, 0.5, 0, 0],
  ]) {
    const result = isolines(points, cells, new Float64Array(values), 0, 2, 4)
    assert.equal(result.coordinates.length, 0)
  }
})
test('saved contour density is bounded', () => {
  for (const divisions of [4, 8, 12, 20])
    assert.equal(restoreAppearance({ style: { divisions } }).style.divisions, divisions)
  assert.equal(restoreAppearance({ style: { divisions: 5000 } }).style.divisions, undefined)
})
