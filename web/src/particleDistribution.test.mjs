import assert from 'node:assert/strict'
import {test} from 'node:test'
import {particleDistribution} from './particleDistribution.ts'

const tracks = [ [3, 2, 0], [3, 1, 10], [3, 1, 20], [3, 4, null], [7, 3, 40], [7, 0, 100] ]
  .map(([outlet, weight, exposure], id) => ({id, outlet, weight, exposure, residence: id+1}))

test('outlet histograms retain partial weight and assign each bin edge once', () => {
  const sample = particleDistribution(tracks,3,'exposure',2)
  assert.equal(sample.coverage,.5)
  assert.equal(sample.mean,7.5)
  assert.deepEqual(sample.quantiles,[0,0,20])
  assert.deepEqual(sample.bins.map(b => b.members.map(m=>m.id)), [[0],[1,2]])
  assert.deepEqual(sample.bins.map(b=>b.fraction),[.25,.25])
  assert.equal(particleDistribution(tracks,3,'residence',10).coverage,1)
  assert.equal(particleDistribution(tracks,7,'exposure',10).bins.length,1)
  assert.equal(particleDistribution(tracks,4,'residence',10),undefined)
})
