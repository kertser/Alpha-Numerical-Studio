import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readScene, sameQuantity, plotQuantity } from './scene.ts'

// Tiny transport fault fixture only. Scientific values are tested with native Elmer.
const ref = { project: 'p', revision: 3, run: 'r', artifact: 'a' }
const source = {
  ...ref,
  mesh_hash: 'mesh',
  input_hash: 'input',
  attempt: 'attempt',
  study: 'study',
  field_hash: 'field',
  quantity: {
    field: 'T',
    association: 'point',
    frame: 0,
    configuration: 'undeformed',
    unit: 'K',
    step: 0,
    components: 1,
    study: 'stationary',
    dtype: 'float64',
    selection: 'all domains',
  },
}
const layer = { ...ref, source }
function packet(meta = {}, index = 2) {
  const bytes = Buffer.concat([
    Buffer.from(new Float64Array([0, 0, 0, 1, 0, 0, 0, 1, 0, 300, 301, 302]).buffer),
    Buffer.from(new Int32Array([0, 1, index, 43, ...(meta.lines === 0 ? [] : [0, 1])]).buffer),
  ])
  const header = Buffer.from(
    JSON.stringify({
      ...layer,
      world: 'm',
      points: 3,
      triangles: 1,
      lines: 1,
      owners: { 43: 'owner' },
      signatures: { 43: 'a'.repeat(64) },
      terminals: [],
      version: 1,
      hash: createHash('sha256').update(bytes).digest('hex'),
      ...meta,
    }),
  )
  const size = Buffer.alloc(4)
  size.writeUInt32LE(header.length)
  return Uint8Array.from(Buffer.concat([size, header, bytes])).buffer
}
test('preserves Float64 and checks byte counts, hash and connectivity', async () => {
  const s = await readScene(packet(), layer)
  assert.ok(s.xyz instanceof Float64Array && s.temp instanceof Float64Array)
  assert.deepEqual([...s.faces], [43])
  const bad = packet()
  new Uint8Array(bad)[bad.byteLength - 1] ^= 1
  await assert.rejects(readScene(bad, layer), /Damaged/)
  await assert.rejects(readScene(packet({ points: 10 }), layer), /Damaged/)
  await assert.rejects(readScene(packet({}, 3), layer), /connectivity/)
})
test('rejects mismatched scientific identities and quantities', async () => {
  await assert.rejects(readScene(packet({ revision: 4 }), layer), /identity/)
  for (const change of [
    { unit: 'm' },
    { association: 'cell' },
    { frame: 1 },
    { step: 2 },
    { components: 2 },
  ]) {
    const modified = { ...source, quantity: { ...source.quantity, ...change } }
    await assert.rejects(readScene(packet({ source: modified }), layer), /Field source mismatch/)
  }
  for (const change of [{ mesh_hash: 'x' }, { input_hash: 'x' }, { attempt: 'x' }, { study: 'x' }]) {
    await assert.rejects(
      readScene(packet({ source: { ...source, ...change } }), layer),
      /Field source mismatch/,
    )
  }
})

test('nodal plots bind the input tensor and selected invariant even for equal field hashes', async () => {
  const evaluation = { field: 'stress', name: 'von Mises stress', derived: true, checksum: 'stress-hash' }
  const selected = { ...source, evaluation, quantity: { ...source.quantity, field: 'nodal', unit: 'Pa' } }
  const expected = { ...ref, source: selected }
  await readScene(packet(expected), expected)
  for (const change of [
    { field: 'velocity' },
    { name: 'Maximum principal stress' },
    { derived: false },
    { checksum: 'other' },
  ]) {
    await assert.rejects(
      readScene(packet({ source: { ...selected, evaluation: { ...evaluation, ...change } } }), expected),
      /Field source mismatch/,
    )
  }
})

test('closed surfaces can have triangles without any feature lines', async () => {
  const scene = await readScene(packet({ lines: 0 }), layer)
  assert.equal(scene.lines.length, 0)
  await assert.rejects(readScene(packet({ triangles: 0, lines: 0 }), layer), /identity/)
  await assert.rejects(readScene(packet({ lines: -1 }), layer), /identity/)
})

test('harmonic structural kinematics bind the projected array and physical units', async () => {
  for (const [field, unit] of [['solid_velocity_phasor', 'm/s'], ['solid_acceleration_phasor', 'm/s^2']]) {
    const evaluation = { field, name: 'Peak vector norm', derived: true, checksum: 'sealed' }
    const quantity = { ...source.quantity, study: 'freq', field: 'nodal', unit, frame: 1, frequency_Hz: 100 }
    const layer = { ...ref, source: { ...source, quantity, evaluation } }
    await readScene(packet(layer), layer)
    for (const change of [{ field: 'velocity' }, { derived: false }]) {
      const incomplete = { ...ref, source: { ...layer.source, evaluation: { ...evaluation, ...change } } }
      await assert.rejects(readScene(packet(incomplete), incomplete), /Field source mismatch/)
    }
  }
})

test('domain potentials reject triangles outside the solved region', async () => {
  const region = (id) => ({
    ...ref,
    surface: 'domain',
    source: {
      ...source,
      quantity: { ...source.quantity, field: 'phil', unit: 'V', selection: 'domain ' + id },
    },
  })
  await readScene(packet(region(43)), region(43))
  await assert.rejects(readScene(packet(region(43)), region(42)), /Field source mismatch/)
  await assert.rejects(readScene(packet(region(42)), region(42)), /connectivity/)
})

test('same numeric array in another field cannot validate a stale viewport frame', () => {
  const selected = { ...source, evaluation: {field: 'velocity', name: 'x', derived: false, checksum: 'v'} }
  assert.ok(sameQuantity(selected, structuredClone(selected)))
  assert.equal(sameQuantity(selected, source), false)
  for (const change of [{name: 'y'}, {field: 'displacement'}, {derived: true}, {checksum: 'other'}])
    assert.equal(sameQuantity(selected, {...selected, evaluation: {...selected.evaluation, ...change}}), false)
  const next = {...selected, quantity: {...source.quantity, frame: 1}}
  assert.equal(plotQuantity(selected), plotQuantity(next))
  assert.equal(sameQuantity(selected, next), false)
})

test('corner quality bins label descending ratios and skew, signed Jacobian and missing samples', async () => {
  const { qualityBin, isQuality } = await import('./meshQuality.ts')
  assert(isQuality('angleSkew') && !isQuality('size') && !isQuality('toString'))
  assert.deepEqual(qualityBin('aspectRatio', 0), ['10', '≥ 10'])
  assert.deepEqual(qualityBin('edgeRatio', 8), ['1.5', '[1.5, 2)'])
  assert.deepEqual(qualityBin('angleSkew', 1), ['0.9', '[0.9, 1)'])
  assert.deepEqual(qualityBin('scaledJacobian', 10), ['0.9', '[0.9, 1]'])
  assert.deepEqual(qualityBin('quality', 12), ['?', 'Missing'])
})

test('mesh references match the physical section, geometry and interpolation order', async () => {
  const { compatibleQuality, qualityAxis } = await import('./meshQuality.ts')
  const view = { metric:'edgeRatio', project:'p', topology:'geo', component:'c', meshFrame:'Cartesian',
    elementOrder:2, metrics:{sectionOffset:.3}, cut:{normal:[0,1,0]} }
  assert(compatibleQuality(view, {...view, run:'other', revision:3, metrics:{sectionOffset:.1+.2}}))
  for (const patch of [{metrics:{sectionOffset:.31}}, {cut:{normal:[1,0,0]}}, {cut:undefined}, {project:'q'},
    {meshFrame:'Axisymmetric'}, {component:'another'}, {topology:'changed'}, {elementOrder:1},
    {elementFamily:'quad9'}, {metric:'quality'}]) assert(!compatibleQuality(view, {...view,...patch}))
  assert.equal(qualityAxis(5,20,true), qualityAxis(9,36,true))
  assert.equal(qualityAxis(5,20,false), 5)
})

test('transient electrothermal and convection recovery requires the matching frame, derived field and units', async () => {
  for (const [field,unit] of [['electric_field','V/m'], ['conduction_current','A/m^2'],
    ['temperature_gradient','K/m'], ['ohmic_loss','W/m^3'], ['heat_advection','W/m^3'],
    ['local_temperature_rate','K/s'], ['material_temperature_rate','K/s'], ['advective_rate','K/s']]) {
    const evaluation = { field, checksum: 'archived', name: ['W/m^3','K/s'].includes(unit) ? field : 'x', derived: true }
    const quantity = { ...source.quantity, study: 'time', frame: 2, time_s: 0.6, field: 'nodal', unit }
    const layer = { ...ref, source: { ...source, evaluation, quantity } }
    await readScene(packet(layer), layer)
    for (const changed of [{ quantity: { ...quantity, frame: 1 } }, { quantity: { ...quantity, time_s: .4 } },
        { evaluation: { ...evaluation, checksum: 'different' } }]) {
      await assert.rejects(readScene(packet({ source: { ...layer.source, ...changed } }), layer), /Field source mismatch/)
    }
    for (const change of [{derived: false}, {field: 'electric_energy'}]) {
      const invalid = { ...ref, source: { ...layer.source, evaluation: { ...evaluation, ...change } } }
      await assert.rejects(readScene(packet(invalid), invalid), /Field source mismatch/)
    }
  }
})

test('transient structural motion validates its time, derived flag and acceleration units', async () => {
  for (const [field, unit] of [['solid_velocity', 'm/s'], ['solid_acceleration', 'm/s^2']]) {
    const evaluation = { field, checksum: 'saved', name: 'x', derived: true }
    const quantity = { ...source.quantity, study: 'time', frame: 2, time_s: .65, field: 'nodal', unit }
    const layer = { ...ref, source: { ...source, evaluation, quantity } }
    await readScene(packet(layer), layer)
    for (const changes of [{ evaluation: {...evaluation, derived: false} },
      { quantity: {...quantity, study: 'stationary', frame: 0} },
      { quantity: {...quantity, unit: 'm'} }]) {
      const invalid = { ...ref, source: { ...layer.source, ...changes } }
      await assert.rejects(readScene(packet(invalid), invalid), /Field source mismatch/)
    }
  }
})
