import { test } from 'node:test'
import assert from 'node:assert/strict'
import { maps, rgba, transfer } from './colors.ts'

test('legend and 1024-entry lookup share endpoints and explicit diverging pivot', () => {
  for (const name of Object.keys(maps)) {
    const { stops } = transfer(name, 300, 290, 330)
    const table = rgba(stops)
    for (const [i, j] of [
      [0, 0],
      [1023, stops.length - 1],
    ]) {
      const actual = [...table.slice(i * 4, i * 4 + 3)].map((c) => c.toString(16).padStart(2, '0')).join('')
      assert.equal('#' + actual, stops[j].color)
    }
    assert.equal(stops[(stops.length - 1) / 2].t, name === 'Blue–red' ? 0.25 : 0.5)
  }
  assert.equal(transfer('Blue–red', 0, 290, 330).name, 'Viridis')
  assert.equal(transfer(undefined, undefined, 1, 1).name, 'Viridis')
})

test('display limits avoid magnifying numerical noise and support fixed and symmetric scales', async () => {
  const { colorLimits } = await import('./colors.ts')
  const r = colorLimits(1e6 - 2e-7, 1e6 + 4e-7)
  assert.equal(r.padded, true)
  assert.ok(r.minimum < 999901 && r.maximum > 1000099)
  assert.deepEqual(colorLimits(-2, 5, 'symmetric'), { minimum: -5, maximum: 5 })
  assert.deepEqual(colorLimits(-2, 5, [-1, 1]), { minimum: -1, maximum: 1 })
  assert.deepEqual(colorLimits(-2, 5, [1, 1]), { minimum: -2, maximum: 5 })
  assert.equal(colorLimits(0, 0).padded, true)
  assert.equal(colorLimits(0, 4e-7).maximum, 4e-7)
})
