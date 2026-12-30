import assert from 'node:assert/strict'
import test from 'node:test'
import { restoreParticleView } from './particleView.ts'

test('a trajectory cursor belongs to its source and sample range', () => {
  const saved = { run: 'a', artifact: 'b', particle: 1, sample: 4, axis: 'Y', plane: 'XZ', shown: true }
  const read = patch => restoreParticleView({ ...saved, ...patch }, 'a', 'b', [2, 5])
  assert.deepEqual(read({ points: [[0, 0, 0]] }), saved)
  for (const patch of [{ run: 'c' }, { artifact: 'c' }, { particle: 0 }, { particle: -1 }, { particle: 2 },
    { sample: -1 }, { sample: 5 }, { sample: .5 }]) assert.equal(read(patch), undefined)
  assert.deepEqual(read({ plane: 'XX', axis: 'x', shown: 'yes' }), { ...saved, plane: 'XY', axis: 'Speed', shown: false })
})
