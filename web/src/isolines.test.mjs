import test from 'node:test'
import assert from 'node:assert/strict'
import { isolines, parseContourLevels } from './isolines.ts'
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

test('explicit levels stay in source units under different color limits', () => {
  const values = parseContourLevels('9e-1, +.125, 1.1')
  assert.deepEqual(values, [0.125, 0.9, 1.1])
  const first = isolines(points, cells, field, 0, 1, values)
  const clipped = isolines(points, cells, field, 0.25, 0.75, values)
  assert.deepEqual(first.levels, [0.125, 0.9])
  assert.deepEqual(clipped, first)
  first.levels.forEach((level, i) => {
    for (let j = 12 * i; j < 12 * (i + 1); j += 3)
      assert(Math.abs(first.coordinates[j] - level) < 1e-14)
  })
  assert.equal(isolines(points, cells, field, 0, 1, values, 3), undefined)
})

test('explicit levels include exact mesh edges once per distinct edge', () => {
  const values = new Float64Array([1, 0, 0, 1])
  const { levels, coordinates } = isolines(points, cells, values, 0, 1, [0, 1])
  assert.deepEqual(levels, [0])
  assert.deepEqual([...coordinates], [1, 0, 0, 0, 1, 0])
})

test('explicit contours reject malformed lists and reopen valid values', () => {
  for (const text of ['', '1, ', '1,1.0', '1e309', '0x1', Array.from({length: 20}, (_, i) => i).join(',')])
    assert.equal(parseContourLevels(text), undefined)
  const contourLevels = [300.125, 308.5]
  assert.deepEqual(restoreAppearance({ style: { contourLevels } }).style.contourLevels, contourLevels)
  assert.equal(restoreAppearance({ style: { contourLevels: [1, 1] } }).style.contourLevels, undefined)
})
