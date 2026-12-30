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

import { pathPosition } from './particleView.ts'
test('particle comparisons interpolate in shared physical time and stop at termination', () => {
  const track = { time_s: [2, 2.25, 3.25], position_m: [[0,0,1], [1,0,1], [3,2,0]] }
  assert.deepEqual(pathPosition(track,2.75),[2,1,.5])
  for (const [i,t] of track.time_s.entries()) assert.deepEqual(pathPosition(track,t),track.position_m[i])
  for (const t of [1,4,NaN]) assert.equal(pathPosition(track,t),undefined)
  assert.deepEqual(pathPosition({time_s:[3],position_m:[[2,1,0]]},3),[2,1,0])
})

test('recovery presentation survives reopening only on the same saved flow', () => {
  const recovery = { axis:'time', release:0, open:true, outlet:3, cursor:2.5 }
  const saved = { run:'a', artifact:'b', particle:0, sample:0, axis:'Y', plane:'XY', shown:true, recovery }
  assert.deepEqual(restoreParticleView(saved, 'a', 'b', [1]), saved)
  assert.equal(restoreParticleView(saved, 'a', 'c', [1]), undefined)
  assert.equal(restoreParticleView({...saved, recovery:{ ...recovery, axis:'X' }}, 'a', 'b', [1]).recovery, undefined)
})
