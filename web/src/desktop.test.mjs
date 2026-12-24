import { test } from 'node:test'
import assert from 'node:assert/strict'
import { placement, accessible } from '../desktop.mjs'
test('desktop placement accepts negative origins, rejects corrupt bounds and missing monitors', () => {
  const b = { left: -1200, top: 40, width: 1000, height: 800, windowState: 'normal' }
  assert.deepEqual(placement({ ...b, untrusted: 'discard' }), b)
  assert.equal(accessible(b, { left: 0, top: 0, width: 1920, height: 1080 }), false)
  assert.equal(accessible(b, { left: -1280, top: 0, width: 1280, height: 1024 }), true)
  for (const change of [
    { left: NaN },
    { height: 0 },
    { width: 90000 },
    { windowState: 'minimized' },
    { windowState: 'fullscreen' },
  ])
    assert.equal(placement({ ...b, ...change }), undefined)
})
