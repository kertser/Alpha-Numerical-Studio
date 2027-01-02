import { test } from 'node:test'
import assert from 'node:assert/strict'
import { recovery, recoveryAt, readRecovery } from './recovery.ts'

function release(time, age, weight, outlet) {
  return { time_s: [time, time+age], summary: { residence_time: age, statistical_weight: weight,
    termination_status: outlet ? 'outlet' : 'wall', termination_boundary: outlet || 2 } }
}
const tracks = [release(0,1,2,2), release(0,2,1,4), release(0,3,5), release(1,1,2,2)]
test('outlet recovery groups simultaneous arrivals, retains wall weight and stops at last observation', () => {
  const result = recovery(tracks, { axis: 'age' })
  assert.deepEqual(result.quantiles, [1,1,2])
  assert.deepEqual(recoveryAt(result,1), { fraction:.4, ids:[1,4] })
  assert.deepEqual(recoveryAt(result,.9999), { fraction:0, ids:[] })
  assert.deepEqual(recoveryAt(result,3), { fraction:.5, ids:[] })
  assert.equal(recoveryAt(result,3.01), undefined)
  const timeline = recovery(tracks, { axis:'time' })
  assert.deepEqual(recoveryAt(timeline,2), { fraction:.5, ids:[2,4] })
})
test('pulse-specific denominator, outlet and zero recovery', () => {
  const result = recovery(tracks,{axis:'age', release:0, outlet:2})
  assert.equal(result.total,8)
  assert.equal(result.fraction,.25)
  assert.deepEqual(result.quantiles,[1,1,1])
  const empty = recovery(tracks,{axis:'age',release:1,outlet:4})
  assert.deepEqual(empty.quantiles,[])
  assert.equal(empty.fraction,0)
  assert.equal(recovery(tracks,{axis:'age',release:3}),undefined)
  assert.equal(readRecovery({axis:'age',open:true,cursor:-1}),undefined)
})
