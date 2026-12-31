import { test } from 'node:test'
import assert from 'node:assert/strict'
import { chartScale, fieldIdentity, readFieldPreferences, recordChoice, matchesField, fieldLabel, displayUnit, plottedField } from './fieldCatalogue.ts'

test('native and evaluated plots resolve their field on the displayed archive frame', () => {
  const address = { run: 'run', revision: 7, artifact: 'artifact', mesh_hash: 'mesh' }
  const pressure = { ...address, quantity: { field: 'pressure', frame: 2, unit: 'Pa' } }
  const fields = [
    { name: 'velocity', hash: 'velocity-hash', mesh: 'mesh', frame: 2, unit: 'm/s' },
    { name: 'pressure', hash: 'pressure-hash', mesh: 'mesh', frame: 2, unit: 'Pa' },
  ]
  assert.deepEqual(plottedField(pressure, pressure, fields),
    { field: 'pressure', name: 'pressure', checksum: 'pressure-hash' })
  const velocity = { ...address, quantity: { field: 'nodal', frame: 2, unit: 'm/s' },
    evaluation: { field: 'velocity', name: 'z', checksum: 'velocity-hash' } }
  assert.deepEqual(plottedField(velocity, pressure, fields), velocity.evaluation)
  assert.equal(plottedField({ ...velocity, artifact: 'old' }, pressure, fields), undefined)
  assert.equal(plottedField({ ...velocity, quantity: { ...velocity.quantity, frame: 1 } }, pressure, fields), undefined)
  assert.equal(plottedField(velocity, pressure, [{ ...fields[0], hash: 'stale' }]), undefined)

  const acoustic = { ...address, quantity: { field: 'pressure_amplitude', frame: 1, unit: 'Pa' } }
  assert.deepEqual(plottedField(acoustic, acoustic, [
    { name: 'acoustic_phasor', hash: 'phasor', mesh: 'mesh', frame: 1, unit: 'Pa' },
  ]), { field: 'acoustic_phasor', name: 'Magnitude', checksum: 'phasor' })
})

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

test('pin and recall quantities across solver frames without storing arrays or checksums', () => {
  const field = { name: 'stress', dimension: 2, unit: 'Pa', layout: 'plane', regions: [1], association: 'point' }
  const choice = { field: fieldIdentity({ ...field, frame: 1, hash: 'old' }), name: 'Tresca equivalent stress' }
  assert.equal(choice.field, fieldIdentity({ ...field, frame: 2, hash: 'new' }))
  assert.notEqual(choice.field, fieldIdentity({ ...field, regions: [2] }))
  assert.notEqual(choice.field, fieldIdentity({ ...field, dimension: 3 }))
  const saved = recordChoice(recordChoice(readFieldPreferences(), choice), choice, true)
  assert.deepEqual(readFieldPreferences(JSON.parse(JSON.stringify(saved))), { pinned: [choice], recent: [choice] })
  assert.deepEqual(recordChoice(saved, choice), saved)
  assert.deepEqual(recordChoice(saved, choice, true).pinned, [])
})

test('pressure and stress legends use engineering prefixes with one multiplier', () => {
  for (const [peak, expected] of [[.025,'mPa'], [.21,'Pa'], [3000,'kPa'], [5e6,'MPa'], [1e9,'GPa']]) {
    const [unit, multiplier] = chartScale('Pa', peak)
    assert.equal(unit, expected)
    assert.ok(peak * multiplier < 1000)
    assert.ok(Math.abs((peak * multiplier) / multiplier - peak) <= Number.EPSILON * peak)
  }
})

test('ion flux uses engineering prefixes on the molar amount only', () => {
  assert.deepEqual(chartScale('mol/(m^2*s)', 4.2e-6), ['µmol/(m²·s)', 1e6])
  assert.deepEqual(chartScale('mol/(m^2*s)', 7.e-8), ['nmol/(m²·s)', 1e9])
  assert.deepEqual(chartScale('mol/(m^2*s)', .004), ['mmol/(m²·s)', 1e3])
  assert.deepEqual(chartScale('mol/(m^2*s)', 0), ['mol/(m²·s)', 1])
})

test('power and current density scale the numerator only', () => {
  assert.deepEqual(chartScale('W/m^3', 1.19e6), ['MW/m³', 1e-6])
  assert.deepEqual(chartScale('W/m^2', 1.5e-5), ['µW/m²', 1e6])
  assert.deepEqual(chartScale('A/m^2', 1050), ['kA/m²', 1e-3])
  assert.deepEqual(chartScale('W/m^3', 0), ['W/m³', 1])
})

test('microstrain scaling requires an identified strain field', () => {
  for (const field of ['small_strain', 'green_strain']) {
    assert.deepEqual(chartScale('1', 2.e-5, field), ['µε', 1e6])
    assert.deepEqual(chartScale('1', .12, field), ['1', 1])
  }
  assert.deepEqual(chartScale('1', 2.e-5, 'u'), ['1', 1])
})

test('search includes quantity names admitted on the selected archive', () => {
  const plate = { name: 'plate_moment', unit: 'N', components: ['xx', 'yy', 'xy'], association: 'point' }
  assert(matchesField('moment trace', plate, 'Nodes', ['In-plane trace']))
  assert(!matchesField('moment trace', plate, 'Nodes'))
})

test('large thermal gradients use kelvins per millimetre without changing the archive', () => {
  assert.deepEqual(chartScale('K/m', 1840), ['K/mm', .001])
  assert.deepEqual(chartScale('K/m', 100), ['K/m', 1])
})
