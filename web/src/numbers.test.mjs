import { test } from 'node:test'
import assert from 'node:assert/strict'
import { settings, presentation, rawValue, defaults, contextLabel } from './numbers.ts'
test('significant digits, exponent modes, raw access and malformed settings', () => {
  const v = 330.44978353725674
  const fmt = presentation(defaults, [])
  assert.equal(fmt.number(v), '330.45')
  assert.equal(rawValue(v), '330.44978353725674')
  assert.equal(fmt.number(-0), '0')
  assert.equal(rawValue(-0), '-0')
  assert.equal(fmt.number(NaN), '—')
  assert.equal(fmt.number(0.00000012), '1.2E-7')
  assert.equal(presentation({ ...defaults, notation: 'engineering' }, []).number(0.00000012), '120E-9')
  assert.equal(presentation({ ...defaults, notation: 'scientific' }, []).number(v), '3.3045E2')
  assert.deepEqual(settings({ notation: 'bad', digits: 51 }), defaults)
})
test('apply host scale before formatting, never apply a missing scale', () => {
  const config = { ...defaults, temperature: '°C' }
  assert.equal(presentation(config, [['°C', 1, 273.15]]).temperature(330.44978353725674), '57.2998')
  assert.equal(presentation(config, []).unit, 'K')
  assert.equal(contextLabel(3, 4, 'result'), 'Historical result r3 · current model r4')
  assert.equal(contextLabel(4, 4, 'result'), 'Current model r4')
})

import { displayLiteral } from './numbers.ts'
test('display conversion splits explicit physical literals only', () => {
  const split = (value) => displayLiteral(value, 'm', ['m', 'mm', 'cm'])
  assert.deepEqual(split('0.015000000 [m]'), { expression: '0.015000000', source_unit: 'm' })
  assert.equal(split('15[mm]').source_unit, 'mm')
  assert.equal(split('depth/2'), undefined)
  assert.equal(split('1[s]'), undefined)
})
