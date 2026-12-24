import { test } from 'node:test'
import assert from 'node:assert/strict'
import { sectionFill } from './caps.ts'

// Independent polygon prisms. An inner loop has identical winding to the exterior.
function section(loops, flip = false, open = false) {
  const xyz = [],
    tri = [],
    faces = []
  for (const loop of loops) {
    for (let i = 0; i < loop.length - (open ? 1 : 0); i++) {
      const a = loop[i],
        b = loop[(i + 1) % loop.length],
        j = xyz.length / 3
      xyz.push(...a, -1, ...b, -1, ...b, 1, ...a, 1)
      tri.push(j, j + 1, j + 2, j, j + 2, j + 3)
      faces.push(1, 1)
    }
  }
  return sectionFill(
    Float64Array.from(xyz),
    Int32Array.from(tri),
    Int32Array.from(faces),
    [{ number: 1, faces: [1], alpha: 60 }],
    { normal: [0, 0, 1], offset: 0, flip },
  )[0]
}
const square = (r) => [
  [-r, -r],
  [r, -r],
  [r, r],
  [-r, r],
]
test('parity keeps a blind cavity open and preserves disconnected material', () => {
  for (const flip of [true, false]) {
    const s = section([square(4), square(2), square(1), square(1).map(([x, y]) => [x + 7, y])], flip)
    assert.equal(s.area, 56)
    assert.equal(s.alpha, 60)
    for (let i = 0; i < s.xyz.length; i += 9) {
      const x = Math.abs((s.xyz[i] + s.xyz[i + 3] + s.xyz[i + 6]) / 3)
      const y = Math.abs((s.xyz[i + 1] + s.xyz[i + 4] + s.xyz[i + 7]) / 3)
      assert.ok(Math.max(x, y) >= 2 || Math.max(x, y) <= 1)
    }
  }
  assert.throws(() => section([square(3)], false, true), /Open/)
})
test('concentric 96-gons give annular area, never a solid disk', () => {
  const circle = (r) =>
    Array.from({ length: 96 }, (_, i) => [
      r * Math.cos((Math.PI * i) / 48),
      r * Math.sin((Math.PI * i) / 48),
    ])
  const s = section([circle(2), circle(1)])
  assert.ok(Math.abs(s.area - 144 * Math.sin(Math.PI / 48)) < 1e-10)
})
