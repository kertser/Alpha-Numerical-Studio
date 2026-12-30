import {test} from 'node:test'
import assert from 'node:assert/strict'
import {circuitSeries} from './circuitSeries.ts'

const ac = (frequency_Hz, current_A, imag_current_A) => ({
  source: {quantity: {study:'freq', frequency_Hz}},
  circuit: [{tag:'loop', current_A, imag_current_A, voltage_V:1, imag_voltage_V:0}],
})

test('voltage divided by complex loop current retains lag and a zero-current gap', () => {
  const response = circuitSeries([ac(50,.1,-.1),ac(100,0,0)],'loop')
  const [first, second] = response.samples
  assert.ok(Math.abs(first.resistance-5) < 1e-12)
  assert.ok(Math.abs(first.reactance-5) < 1e-12)
  assert.equal(first.phase,45)
  assert.ok(Math.abs(first.impedance-Math.sqrt(50)) < 1e-12)
  assert.equal(second.current,0)
  assert.equal(second.impedance,null)
  assert.equal(second.phase,null)
  assert.equal(second.resistance,null)
})

test('do not join missing branches, partial phasors or out of order outputs', () => {
  const a=ac(50,.2,.3), b=ac(100,.2,0)
  assert.equal(circuitSeries([b,a],'loop'),undefined)
  assert.equal(circuitSeries([a,b],'missing'),undefined)
  delete b.circuit[0].imag_current_A
  assert.equal(circuitSeries([a,b],'loop'),undefined)
})

test('time histories preserve the saved sign and exclude impedance metrics', () => {
  const response=circuitSeries([1,2].map(time_s=>({
    source:{quantity:{study:'time',time_s}},
    circuit:[{tag:'coil',voltage_V:-time_s,current_A:-1}],
  })),'coil')
  assert.deepEqual(response.metrics.map(m=>m[0]),['current','voltage'])
  assert.equal(response.samples[1].voltage,-2)
})
