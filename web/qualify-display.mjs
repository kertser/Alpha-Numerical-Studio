import { readFileSync } from 'node:fs'
import { strict as assert } from 'node:assert'
import { projection, clearMask, solid, visibilityOf } from './src/visibility.ts'
import { capture, reapply } from './src/viewState.ts'

const [pair, triple, bore] = JSON.parse(readFileSync(0, 'utf8'))
const state = solid()
function shown(b, object, inspect = false) {
  const mask = { ...clearMask(), object }
  const result = projection(b, mask, state, inspect)
  return b.entities.edge.filter((e) => !result.invisibleCurves.includes(e.number))
}
// Reviewed candidate's test for whether to emit each edge.
function before(b, object) {
  const hidden = new Set(visibilityOf(b, { ...clearMask(), object }, state).hidden)
  return b.entities.edge.filter((e) => !e.up.length || !e.up.every((f) => hidden.has(f)))
}
function benchmark(fn, b, off) {
  const times = []
  let count
  for (let batch = 0; batch < 51; batch++) {
    const start = performance.now()
    for (let i = 0; i < 200; i++) count = fn(b, off).length
    if (batch) times.push(((performance.now() - start) * 1000) / 200)
  }
  times.sort((a, b) => a - b)
  return { edges: count, median_us: times[24], p95_us: times[47] }
}
const evidence = {
  node: process.version,
  kernel: pair.kernel,
  cpu: 'Mask and native edge eligibility only, microseconds per update averaged over 200 iterations',
  checks: [],
}
for (const b of [pair, triple, bore]) {
  const off = b.entities.object.slice(1).map((o) => o.number)
  const initial = JSON.stringify(b.entities)
  const outer = shown(b, off)
  const inspection = shown(b, off, true)
  evidence.checks.push({
    topology: b.topology,
    domains: b.entities.domain.length,
    objects: b.entities.object.length,
    before: benchmark(before, b, off),
    surface: benchmark(shown, b, off),
    inspection: inspection.length,
  })
  if (b === bore) {
    assert.equal(outer.length, 14)
    assert.equal(outer.filter((e) => b.metrics.edge[e.number - 1].radius).length, 2)
  } else {
    assert.equal(outer.length, 12)
    assert.ok(outer.every((e) => !b.metrics.edge[e.number - 1].radius))
    assert.ok(inspection.length > outer.length)
    assert.equal(
      shown(
        b,
        b.entities.object.map((o) => o.number),
      ).length,
      0,
    )
    for (const o of b.entities.object) {
      const saved = capture(b, { ...clearMask(), object: [o.number] }, state)
      const restored = reapply(b, saved)
      assert.deepEqual(restored.mask.object, [o.number])
      assert.deepEqual(restored.unresolved, [])
    }
  }
  assert.equal(JSON.stringify(b.entities), initial)
}
assert.equal(shown(pair, [1]).length, 2)
console.log(JSON.stringify(evidence, null, 2))
