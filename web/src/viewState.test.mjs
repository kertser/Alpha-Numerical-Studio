import { test } from 'node:test'
import assert from 'node:assert/strict'
import { capture, reapply } from './viewState.ts'
import { clearMask, changeMask, solid } from './visibility.ts'
const build = (list, topology = 'old') => {
  const entities = {}
  for (const level of ['domain', 'boundary', 'object'])
    entities[level] = list.map((owner, i) => ({
      number: i + 1,
      owners: [owner],
      signature: [1, 2, 3],
      up: [],
      down: [i + 1],
    }))
  return { component: 'A', project: 'P', topology, unit: 'mm', entities }
}
const old = build(['a', 'b'])
test('remap masks and opacity independently; reject number reuse or ambiguous domains', () => {
  const saved = capture(
    old,
    { object: [1], domain: [2], boundary: [1] },
    { body: { 1: 40 }, face: { 2: 20 } },
  )
  const next = reapply(build(['b', 'a', 'c'], 'new'), saved)
  assert.deepEqual(next.mask, { object: [2], domain: [1], boundary: [2] })
  assert.deepEqual(next.appearance, { body: { 2: 40 }, face: { 1: 20 } })
  const lost = reapply(build(['b', 'c', 'b'], 'changed'), saved)
  assert.deepEqual(lost.mask, clearMask())
  assert.equal(lost.unresolved.length, 5)
  assert.deepEqual(reapply({ ...old, component: 'B' }, saved).mask, clearMask())
})
test('isolation includes future exclusions and fails open when the target disappears', () => {
  const saved = capture(old, changeMask(old, clearMask(), 'object', [1], 'isolate'), solid())
  assert.deepEqual(reapply(build(['b', 'a', 'c'], 'new'), saved).mask.object, [1, 3])
  const lost = reapply(build(['b', 'c'], 'new'), saved)
  assert.deepEqual(lost.mask, clearMask())
  assert.match(lost.unresolved[0], /isolation object #1/)
})
test('object transparency tracks stable ownership even across a unit change', () => {
  const saved = capture(old, clearMask(), { ...solid(), object: { 1: 40 }, body: { 1: 20 } })
  const result = reapply({ ...build(['b', 'a'], 'new'), unit: 'cm' }, saved)
  assert.deepEqual(result.appearance.object, { 2: 40 })
  assert.deepEqual(result.appearance.body, {})
  assert.equal(result.unresolved.length, 1)
})
