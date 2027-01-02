import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import {
  asChoice,
  cryogenicCards,
  opticalCard,
  customCard,
  engineeringCards,
  exchangeSchema,
  importDrafts,
  missing,
  nativeCards,
  overrides,
  parseDraft,
  parseIndexRows,
  parseLossRows,
  planarConductivityAxes,
  schema,
} from './materials.ts'

const inputs = ['k', 'rho', 'Cp', 'sigma', 'nu', 'E', 'alpha', 'eps', 'mur', 'epsr'].map((key, i) => ({
  key,
  label: key,
  unit: ['W/(m*K)', 'kg/m^3', 'J/(kg*K)', 'S/m', '1', 'Pa', '1/K', '1', '1', '1'][i],
}))
const read = (path) => readFileSync(new URL(path, import.meta.url))
const data = read('./engineering.json')
const cards = engineeringCards(JSON.parse(data))
const manifest = JSON.parse(read('../../experiments/p3b2/workflow/engineering.json'))
test('pinned engineering sources, distinct IDs, bounded finite data and reference admission', () => {
  assert.equal(createHash('sha256').update(data).digest('hex'), manifest.sha256)
  assert.equal(new Set(cards.map((c) => c.id)).size, 1215)
  assert.equal(cards.filter((c) => c.kind === 'sample').length, 6)
  for (const c of cards) {
    assert.ok(c.citation && c.grade && c.conditions)
    for (const x of Object.values(c.properties)) assert.ok(Number.isFinite(+x) && +x > 0)
  }
  const limestone = cards.find((c) => c.grade === '18_11')
  assert.deepEqual(missing(limestone, ['rho', 'k', 'Cp', 'sigma']), ['sigma'])
  const choice = asChoice(limestone, inputs)
  assert.equal(choice.library, '')
  assert.deepEqual(choice.properties, { k: '2.8803', rho: '2684.5', Cp: '826' })
  const water = cards.find((c) => c.id === 'fluid:7732-18-5')
  assert.ok(Math.abs(Number(water.properties.rho) - 998.2) < 0.1)
  assert.equal(
    new Set(cards.filter((c) => c.id.startsWith('crystal:')).map((c) => c.name.split(' · ')[0])).size,
    1087,
  )
})
test('directional conductivity checks the axes used by the thermal model', () => {
  const plate = { properties: { kxx: '20', kyy: '5', rho: '1000' } }
  assert.deepEqual(missing(plate, ['rho', 'k'], false, planarConductivityAxes), [])
  assert.deepEqual(missing(plate, ['rho', 'k']), ['kzz'])
  assert.deepEqual(missing({ properties: { k: '8' } }, ['k'], false, planarConductivityAxes), [])
})
test('reference assignment admits only applicable physical properties and retains provenance', () => {
  const water = cards.find((c) => c.id === 'fluid:7732-18-5')
  const choice = asChoice(water, inputs.filter((p) => p.key === 'rho'))
  assert.deepEqual(choice.properties, { rho: water.properties.rho })
  assert.equal(choice.library, '')
  assert.equal(choice.custom.acknowledged, false)
  assert.match(choice.custom.conditions, /293.15 K.*101325 Pa.*liquid/)
  assert.throws(() => asChoice(water, inputs.filter((p) => p.key === 'epsr')), /no properties supported/)

  const optical = opticalCard({ name: 'Optical extinction', properties: { k: '0.04' } })
  assert.throws(() => asChoice(optical, inputs), /no properties supported/)
})

test('NIST 316 allows drafts and explicitly evaluated constants within each fit range', () => {
  const stainless = cryogenicCards(JSON.parse(read('./nist-cryogenic.json'))).find(
    (c) => c.id === 'nist:ss-316',
  )
  const draft = asChoice(stainless, inputs)
  assert.deepEqual(draft.properties, {})
  assert.match(draft.custom.citation, /trc.nist.gov/)
  assert.deepEqual(missing({ ...stainless, properties: draft.properties }, ['rho', 'k']), ['rho', 'k'])

  const choice = asChoice(stainless, inputs, 293.15, ['k', 'Cp', 'E'])
  assert.match(choice.custom.conditions, /293.15 K/)
  assert.ok(Number(choice.properties.k) > 14 && Number(choice.properties.k) < 17)
  assert.ok(Number(choice.properties.Cp) > 450 && Number(choice.properties.Cp) < 520)
  assert.ok(Number(choice.properties.E) > 180e9 && Number(choice.properties.E) < 220e9)
  assert.equal(choice.properties.rho, undefined)

  assert.doesNotThrow(() => asChoice(stainless, inputs, 300, ['k']))
  assert.throws(() => asChoice(stainless, inputs, 300, ['E']), /294 K/)
  assert.throws(() => asChoice(stainless, inputs, 301, ['k']), /300 K/)
  assert.throws(() => asChoice(stainless, inputs, NaN, ['k']), /Choose a temperature/)
  assert.throws(
    () => asChoice(stainless, [{ key: 'k', label: 'Conductivity', unit: 'S/m' }], 293),
    /no properties supported/,
  )
})

test('resolved preset fields produce only edited overrides', () => {
  const base = { k: '238', rho: '2700', E: '70e9', nu: '0.33', alpha: '23e-6' }
  const properties = Object.fromEntries(
    inputs.filter((p) => base[p.key]).map((p) => [p.key, base[p.key] + ' ' + p.unit]),
  )
  const [c] = nativeCards([{ name: 'Aluminum', properties, assignable: true }], inputs)
  const choice = asChoice(c, inputs)
  assert.deepEqual(choice.properties, base)
  assert.deepEqual(overrides(choice.properties, base), {})
  assert.deepEqual(overrides({ ...choice.properties, rho: '', E: '66e9' }, base), { E: '66e9' })
})
test('personal material exchange is bounded, atomic and cannot grant preset trust', async () => {
  const draft = {
    name: 'Copper',
    grade: '',
    citation: 'Specimen',
    conditions: '',
    properties: { rho: '8800' },
  }
  const file = (entries) => new File([JSON.stringify({ schema, entries })], 'draft.json')
  const [d] = await importDrafts(file([draft]), inputs, [])
  const card = customCard(d)
  assert.equal(card.kind, 'custom')
  assert.equal(asChoice(card, inputs).library, '')
  await assert.rejects(importDrafts(file([draft, draft]), inputs, []))
  await assert.rejects(importDrafts(file([draft]), inputs, [draft]))
  await assert.rejects(importDrafts(file([draft]), inputs, Array(500).fill(draft)))
  await assert.rejects(importDrafts(file([{ ...draft, acknowledged: true }]), inputs, []))
  for (const properties of [
    { nu: '1' },
    { rho: 'length' },
    { k: '1[m]' },
    { Cp: 'Infinity' },
    { E: '1e309' },
    { mu: '1' },
    { eps: '-1' },
    {},
  ]) {
    assert.throws(() => parseDraft({ ...draft, properties }, inputs))
  }
})

test('optical card exchange preserves independent sources and the shared wavelength range', async () => {
  const index = { name: 'Calibrated glass', grade: '', conditions: '', citation: 'Refractometry',
    properties: {}, index_nm: [[450, 1.55], [650, 1.51]] }
  const card = { ...index,
    medium_loss: { quantity: 'kappa', citation: 'Absorption measurement', samples_nm: [[500, 0], [700, 1e-7]] },
    medium_scattering: { citation: 'Scattering measurement', samples_nm: [[425, 2], [600, 1]] },
  }
  const format = exchangeSchema([card])
  assert.equal(format, 'studio.materials/3')
  assert.equal(exchangeSchema([index]), 'studio.materials/2')
  const [restored] = await importDrafts(new File([JSON.stringify({ schema: format, entries: [card] })], 'optical.json'), inputs, [])
  assert.deepEqual(restored, card)
  assert.deepEqual(customCard(restored).wavelength, [500, 600])
  assert.throws(() => parseDraft({ ...card, index_nm: undefined }, inputs), /refractive index table/)
  assert.throws(() => parseDraft({ ...card, medium_scattering: { ...card.medium_scattering,
    samples_nm: [[425, 0], [475, 1]] } }, inputs), /shared wavelength range/)
  assert.throws(() => parseDraft({ ...card, medium_scattering: { ...card.medium_scattering, citation: '' } }, inputs), /source/)
})

test('optical tables retain every wavelength sample and reject unknown formats', async () => {
  const { opticalSamples } = await import('./optical.ts')
  const records = JSON.parse(readFileSync(new URL('./optical.json', import.meta.url)))
  let tables = 0,
    samples = 0
  for (const record of records) {
    for (const [key, value] of Object.entries(record.properties)) {
      const table = opticalSamples(key, value)
      if (!key.includes('λ')) {
        assert.equal(table, undefined)
        continue
      }
      assert.ok(table, record.name)
      tables++
      samples += table.rows.length
    }
  }
  assert.equal(tables, 130)
  assert.equal(samples, 104993)
  assert.equal(opticalSamples('1 · λ (µm), k', '0.1 3\n0.2 NaN'), undefined)
})

test('personal index tables retain SI properties and are checked again at import', async () => {
  const index_nm = parseIndexRows('450\t1.62\r\n550, 1.52\n650 1.5')
  const specimen = { name: 'Test', grade: 'A', citation: 'Fixture', conditions: '25 C',
    properties: { rho: '2700' }, index_nm }
  const file = new File([JSON.stringify({ schema: 'studio.materials/2', entries: [specimen] })], 'library.json')
  const [draft] = await importDrafts(file, inputs, [])
  assert.deepEqual(draft, specimen)
  const card = customCard(draft)
  assert.deepEqual(card.wavelength, [450, 650])
  assert.deepEqual(card.indexCurve, [[450, 1.62], [550, 1.52], [650, 1.5]])
  assert.deepEqual(asChoice(card, inputs).properties, { rho: '2700' })
  for (const text of ['400 1', '500 1\n450 2', '400 1\n400 2', '400 1 3\n450 2', '400 1\n500 NaN',
    '400,,1\n500,2', '400 -1\n500 2', '400 1\n500 0x2', '400 1\n500 1e500'])
    assert.throws(() => parseIndexRows(text))
  for (const rows of [[[1, 1], [1, 2]], [[0, 1], [2, 1]], [[1, '2'], [2, 1]], Array(4097).fill([1, 1])])
    assert.throws(() => parseDraft({ ...specimen, index_nm: rows }, inputs))
})

test('independent spectral attenuation accepts zero, rejects missing or ambiguous values', () => {
  assert.deepEqual(parseLossRows('400,0\r\n500\t1.2e-7'), [[400,0],[500,1.2e-7]])
  for (const row of ['400,2','0,1','500,','500,0x20','500,-1','500,1,2','500,1e999','500,1e10'])
    assert.throws(() => parseLossRows('400,1\n'+row))
})
