import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { personal } from './optical.ts'

test('optical reference records have distinct identities and cannot confer stationary admission', () => {
  const records = JSON.parse(readFileSync(new URL('./optical.json', import.meta.url)))
  assert.equal(records.length, 256)
  for (const key of ['name', 'path', 'digest'])
    assert.equal(new Set(records.map((row) => row[key])).size, records.length)
  assert.equal(new Set(records.map((row) => row.path.split('/')[1])).size, records.length)
  let sections = 0
  for (const row of records) {
    assert.ok(row.optical && row.note && row.aliases.length)
    assert.match(row.digest, /^[0-9a-f]{64}$/)
    assert.equal(row.assignable, undefined)
    assert.ok(Object.keys(row.properties).length)
    sections += Object.keys(row.properties).length
    for (const [heading, body] of Object.entries(row.properties)) {
      if (heading.includes('formula')) {
        assert.match(body, /^λ .*\nCoefficients .+/)
      } else {
        const columns = heading.split(',').length
        for (const line of body.split('\n')) {
          const values = line.trim().split(/\s+/).map(Number)
          assert.equal(values.length, columns, row.path)
          assert.ok(values.every(Number.isFinite) && values[0] > 0, row.path)
        }
      }
    }
  }
  assert.equal(sections, 259)
})
test('personal optical files are bounded inert previews, even when named after admitted materials', async () => {
  const file = (value) => new File([JSON.stringify(value)], 'optical_materials.json')
  const [record] = await personal(file({ Copper: { n: '1.5', assignable: true, sigma: '10' } }))
  assert.equal(record.name, 'Personal · Copper')
  assert.equal(record.assignable, false)
  assert.deepEqual(record.properties, { n: '1.5' })
  await assert.rejects(personal(file({ broken: {} })))
  await assert.rejects(personal(file({ large: { n: '1'.repeat(2_000_001) } })))
})
