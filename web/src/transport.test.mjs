import assert from 'node:assert/strict'
import test from 'node:test'
import { transportReadings } from './transport.ts'

test('balanced streams retain molar transport without a defined concentration mean', () => {
  assert.deepEqual(transportReadings({ outward_m3_s: 0, advective_mol_s: -0.2, mixed_mol_m3: null }), [
    ['Net outward flow', 0, 'm³/s'],
    ['Advective molar flow', -0.2, 'mol/s'],
    ['Flow-weighted concentration', null, 'mol/m³'],
  ])
  assert.deepEqual(transportReadings({ outward_m3_s: -0.1, mixed_K: 300 })[1],
    ['Flow-weighted temperature', 300, 'K'])
})
