import { test } from 'node:test'
import assert from 'node:assert/strict'
import { radiationFaces, visibilityOf, changeMask, solid, clearMask } from './visibility.ts'
// Native through-cylinder fixture. The common volume is 3.
const build = {
  dimension: 3,
  entities: {
    object: [
      { number: 1, down: [1, 3] },
      { number: 2, down: [2, 3, 4] },
    ],
    domain: [1, 2, 3, 4].map((number) => ({ number })),
    boundary: [[1], [1], [1], [1], [1], [2], [2], [2, 3], [1, 3], [3, 4], [4], [4], [1]].map((up, i) => ({
      number: i + 1,
      up,
    })),
  },
}
test('object contribution and domain overrides preserve the last visible neighbor', () => {
  for (const [object, expected] of [
    [2, [6, 7, 11, 12]],
    [1, [1, 2, 3, 4, 5, 13]],
  ]) {
    const m = changeMask(build, clearMask(), 'object', [object], 'hide')
    assert.deepEqual(visibilityOf(build, m, solid()).hidden, expected)
    const none = changeMask(build, m, 'object', [3 - object], 'hide')
    assert.equal(visibilityOf(build, none, solid()).hidden.length, 13)
    const restored = changeMask(build, none, 'object', [3 - object], 'show')
    assert.deepEqual(visibilityOf(build, restored, solid()).hidden, expected)
    const core = changeMask(build, none, 'domain', [3], 'show')
    assert.deepEqual(visibilityOf(build, core, solid()).hidden, [1, 2, 3, 4, 5, 6, 7, 11, 12, 13])
  }
  const fade = { body: { 3: 40 }, face: {} }
  assert.deepEqual(visibilityOf(build, clearMask(), fade).opacity, {})
  for (let bits = 0; bits < 16; bits++) {
    const domain = [1, 2, 3, 4].filter((d) => bits & (1 << (d - 1)))
    const result = visibilityOf(build, { ...clearMask(), domain }, fade)
    for (const f of build.entities.boundary) {
      assert.equal(
        result.hidden.includes(f.number),
        f.up.every((n) => domain.includes(n)),
      )
      assert.equal(
        result.opacity[f.number],
        f.up.filter((n) => !domain.includes(n)).join() === '3' ? 40 : undefined,
      )
    }
  }
})

import { projection } from './visibility.ts'
test('only the exposed pair can suppress an imprint, including on curved walls', () => {
  const shape = {
    ...build,
    smooth: {
      1: [
        [3, 8],
        [7, 9],
      ],
      2: [[9]],
    },
    entities: {
      ...build.entities,
      edge: [
        { number: 1, up: [3, 7, 8, 9] },
        { number: 2, up: [9] },
      ],
      point: [{ number: 1, up: [1, 2] }],
    },
  }
  for (const object of [[1], [2]]) {
    const mask = { ...clearMask(), object }
    const envelope = projection(shape, mask, solid(), false)
    assert.deepEqual(envelope.invisibleCurves, [1, 2])
    assert.deepEqual(envelope.invisiblePoints, [1])
    assert.ok(!projection(shape, mask, solid(), true).invisibleCurves.includes(1))
  }
  const bore = projection(shape, { ...clearMask(), domain: [2, 3, 4] }, solid(), false)
  assert.ok(!bore.hidden.includes(9))
  assert.ok(!bore.invisibleCurves.includes(1))
})

test('hidden contributors cannot tint shared material or erase other visibility overrides', () => {
  const mask = { ...clearMask(), domain: [4], boundary: [1] }
  const off = changeMask(build, mask, 'object', [2], 'hide')
  assert.deepEqual(visibilityOf(build, off, { ...solid(), object: { 2: 20 } }).opacity, {})
  assert.deepEqual(changeMask(build, off, 'object', [2], 'show'), mask)
  assert.equal(visibilityOf(build, off, { ...solid(), object: { 1: 40 } }).opacity[8], 40)
})

test('radiation visibility excludes stale assignments, internal faces and a fully masked exterior', () => {
  const final = { ...build, final: true }
  const row = { kind: 'acpr.swr', selection: { level: 'boundary', entities: [2, 3] } }
  assert.deepEqual(radiationFaces(final, [row]), [2, 3])
  assert.deepEqual(radiationFaces(build, [row]), [])
  assert.deepEqual(radiationFaces(final, [{ ...row, review: {} }]), [])
  for (const entities of [[8], [777], [1,2,3,4,5,6,7,11,12,13]])
    assert.deepEqual(radiationFaces(final, [{ ...row, selection: { level: 'boundary', entities } }]), [])
  const prior = { ...clearMask(), boundary: [12] }
  const hidden = changeMask(final, prior, 'boundary', radiationFaces(final, [row]), 'hide')
  assert.deepEqual(changeMask(final, hidden, 'boundary', [2, 3], 'show'), prior)
})
