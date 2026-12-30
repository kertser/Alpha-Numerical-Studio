import assert from 'node:assert/strict'
import {test} from 'node:test'
import {outletCurve, particleDistribution, exposurePairs, exposureIntervals, restoreDoseView} from './particleDistribution.ts'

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

test('paired observations use complete tracks only and preserve true zero exposure', () => {
  assert.deepEqual(exposurePairs(tracks,3).map(p=>p.id),[0,1,2])
  assert.deepEqual(exposurePairs(tracks).map(p=>p.rate),[0,5,20/3,8])
  assert.equal(exposurePairs([{...tracks[1],residence:0}])[0].rate,null)
  assert.deepEqual(exposurePairs([{...tracks[2],residence:NaN}]),[])
})


test('exposure increments keep partial coverage and zero-duration segments out of the fluence rate', () => {
  const rows = exposureIntervals({
    start_s: 4, elapsed_s: [0, .5, 1.5, 1.5, 2], covered_s: [0, .5, 1, 1, 1.5],
    samples_J_m2: [0, 2, 3, 3, 3], all_bands_J_m2: [0, 3, 6, 6, 9],
  }, true)
  assert.deepEqual(rows.map(r => r.value), [4, null, null, 0])
  assert.deepEqual(rows.map(r => r.total), [6, null, null, 6])
  assert.equal(rows[0].coordinate, 4.25)
  assert.equal(rows[3].end, 6)
})

test('exposure view restricts selections to the recalled report', () => {
  const saved = { band:'1', particle:7, outlet:'3', metric:'time', count:5, bin:3,
    history:true, flowClock:true, compare:false, rate:true, cursor:8 }
  assert.deepEqual(restoreDoseView(saved, 2, [6,7], [3]), saved)
  const next = restoreDoseView({...saved, bin:9, cursor:-1}, 1, [0], [10])
  assert.deepEqual([next.band,next.particle,next.outlet,next.bin,next.cursor], ['all',0,'',undefined,0])
})

test('outlet curves group ties and bound the strictly subthreshold share using partial tracks', () => {
  const data = [...tracks, { ...tracks[3], id:6, lowerBound:10, weight:2 }, { ...tracks[1], id:7, weight:2 }]
  const curve = outletCurve(data,3,false)
  assert.equal(curve.total,12)
  assert.equal(curve.coverage,.5)
  assert.deepEqual(curve.steps.map(s => s.x),[0,10,20])
  assert.deepEqual(curve.below(0), {minimum:0, maximum:0})
  assert.deepEqual(curve.below(10), {minimum:2/12, maximum:6/12})
  assert.deepEqual(curve.below(10.01), {minimum:5/12, maximum:11/12})
  assert.deepEqual(curve.below(25), {minimum:.5, maximum:1})
  const arrival = outletCurve(data,3,true)
  assert.equal(arrival.coverage,1)
  assert.deepEqual(arrival.below(4), {minimum:.5, maximum:.5})
  assert.equal(outletCurve(data,4,true), undefined)
})

test('exposure and time thresholds restore independently, including exact zero', () => {
  const next = restoreDoseView({metric:'exposureCDF',cutoff_s:0,cutoff_J_m2:5000},1,[0],[10])
  assert.deepEqual([next.metric, next.cutoff_s, next.cutoff_J_m2],['exposureCDF',0,5000])
  const bad = restoreDoseView({...next, cutoff_s:Infinity,cutoff_J_m2:-1},1,[0],[10])
  assert.equal(bad.cutoff_s, undefined)
  assert.equal(bad.cutoff_J_m2, undefined)
})
