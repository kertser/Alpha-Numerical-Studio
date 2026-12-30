import { test } from 'node:test'
import assert from 'node:assert/strict'
import { matchesField, fieldLabel, displayUnit } from './fieldCatalogue.ts'

test('native names, symbols, units and derived quantities find the archived parent field', () => {
  const match = (query, name, unit = '', components = []) =>
    matchesField(query, { name, unit, components, association: 'point' }, 'Nodes')
  assert(match('T', 'temperature', 'K'))
  assert(!match('T', 'stress', 'Pa'))
  assert(match('von Mises xx', 'stress', 'Pa', ['xx', 'yy']))
  assert(match('σ Pa', 'stress', 'Pa'))
  assert(match('m²/s²', 'kinetic_energy', 'm^2/s^2'))
  assert(match('acpr.absp imaginary', 'acoustic_phasor', 'Pa', ['Real', 'Imaginary']))
  assert(match('unknown', 'unknown_native_field'))
  assert.equal(fieldLabel('custom_solver_field'), 'custom_solver_field')
})

test('SI display exponents never rewrite longer powers', () => {
  assert.equal(displayUnit('mol/(m^2*s) · mol/m^3'), 'mol/(m²*s) · mol/m³')
  assert.equal(displayUnit('m^20 m^2.5'), 'm^20 m^2.5')
})
