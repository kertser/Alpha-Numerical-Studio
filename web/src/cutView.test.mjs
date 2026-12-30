import { test } from 'node:test'
import assert from 'node:assert/strict'
import { saveView, readView, legacyKey, sectionPosition } from './cutView.ts'
const cut = { normal: [1, 0, 0], position: 0.5, contours: 0, outline: false }
const primary = {
  project: 'p',
  revision: 1,
  run: 'r',
  artifact: 'a',
  source: { quantity: { field: 'pressure', unit: 'Pa' } },
}
const evaluation = { field: 'velocity', name: 'Magnitude', checksum: 'v', derived: true }
const layer = { ...primary, cut, source: { quantity: { field: 'nodal', unit: 'm/s' }, evaluation } }
test('portable cut binds scale to run, field and expression', () => {
  const scale = { palette: 'Blue–red', centerK: 0, limits: [-2, 2] }
  const saved = saveView(layer, scale)
  assert.deepEqual(readView(layer, saved), { plane: cut, scale })
  for (const other of [
    primary,
    { ...layer, run: 'b' },
    { ...layer, revision: 2 },
    ...[{ name: 'x' }, { checksum: 'q' }].map((change) => ({
      ...layer,
      source: { ...layer.source, evaluation: { ...evaluation, ...change } },
    })),
  ]) {
    assert.throws(() => readView(other, saved))
  }
})
test('only primary field restores legacy geometry and ignores extraneous style', () => {
  const saved = JSON.stringify({ dataset: legacyKey(primary), plane: cut, scale: { limits: [1, 0] } })
  assert.deepEqual(readView(primary, saved), { plane: cut })
  assert.throws(() => readView(layer, saved))
})
test('portable cut rejects invalid scale data', () => {
  for (const scale of [
    { palette: 'toString' },
    { limits: [1, 1] },
    { limits: [-1e308, 1e308] },
    { limits: 'log' },
    { centerK: '0' },
  ])
    assert.throws(() => readView(layer, saveView(layer, scale)))
})

test('signed offsets refer to the actual projected mesh limits', () => {
  assert.equal(sectionPosition([-3,7], 0), .3)
  assert.equal(sectionPosition([-7,3], 0), .7)
  for (const x of [-3, 7, 10, NaN, Infinity]) assert.equal(sectionPosition([-3,7], x), undefined)
  assert.equal(sectionPosition([1,1], 1), undefined)
})
