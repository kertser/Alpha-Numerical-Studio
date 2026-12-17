const assert = require('node:assert/strict')
const test = require('node:test')
const { readFileSync } = require('node:fs')
const { beer, channel, exposure } = require('../../docs/ui/js/science.js')

test('Beer–Lambert matches the native optical and dose qualification', () => {
  const baseline = JSON.parse(readFileSync('packaging/reference.json', 'utf8')).optical
  const values = { power: 1, fraction: 0.25, mu254: 2, mu320: 2, distance: 0.875, time: 3, volume: 1 }
  const result = beer(values)
  assert.ok(Math.abs(result.absorbed / baseline.absorbed_W - 1) < baseline.relative_tolerance)
  assert.ok(Math.abs(result.meanDose / baseline.mean_absorbed_energy_J_m3 - 1) < baseline.relative_tolerance)
  assert.ok(Math.abs(result.absorbed + result.transmitted - 1) < 1e-14)
  assert.equal(beer({ ...values, mu254: 0, mu320: 0 }).transmitted, 1)
  assert.ok(beer({ ...values, mu254: 1e-18, mu320: 0 }).absorbed > 0)
  assert.throws(() => beer({ ...values, volume: 0 }), RangeError)
})
test('planar Poiseuille reproduces the channel qualification inputs and viscosity control', () => {
  const values = { gap: 0.01, length: 0.2, viscosity: 0.001, density: 1000, velocity: 0.001 }
  const result = channel(values)
  assert.ok(Math.abs(result.pressure - 0.024) < 1e-14)
  assert.equal(result.centerline, 0.0015)
  assert.equal(result.flowPerWidth, 0.00001)
  assert.equal(result.trace(0), 0)
  assert.equal(result.trace(0.5), 1)
  assert.equal(result.trace(1), 0)
  assert.ok(Math.abs(channel({ ...values, viscosity: 0.01 }).pressure / result.pressure - 10) < 1e-12)
  assert.throws(() => channel({ ...values, gap: 0 }), RangeError)
})
test('constant fluence integrates over time with the particle-exposure convention', () => {
  // First band and batch of the stationary/narrow Lagrangian dose fixture.
  assert.equal(exposure({ fluence: 2, residence: 5 }).dose, 10)
  assert.equal(exposure({ fluence: 7, residence: 2 }).dose, 14)
  assert.deepEqual(exposure({ fluence: 0, residence: 2 }), { dose: 0, trace: null })
  assert.throws(() => exposure({ fluence: 7, residence: -2 }), RangeError)
})
