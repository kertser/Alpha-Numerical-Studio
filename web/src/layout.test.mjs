import { test } from 'node:test'
import assert from 'node:assert/strict'
import { initial, restore, move, arrange, show, resize } from './layout.ts'
const frame = { width: 1400, height: 800, left: 0, top: 0 }
test('split, tab, float, hide, clamp, restore', () => {
  const l = initial()
  move(l, 'data', 'tree', 'below')
  assert.equal(arrange(l, frame).slots.length, 5)
  move(l, 'inspect', null)
  l.floats[0].left = 9999
  const s = arrange(l, frame).slots.at(-1)
  assert.equal(s.rect.left + s.rect.width, 1400)
  move(l, 'inspect', 'data')
  assert.deepEqual(arrange(l, frame).slots[1].tabs, ['inspect', 'data'])
  l.hidden.push('inspect')
  assert.equal(arrange(l, frame).slots[1].active, 'data')
  show(l, 'inspect')
  resize(l, '', 1.8)
  assert.equal(l.root.ratio, 0.9)
  const raw = { current: 'Desk', version: 1, layouts: { Desk: l } }
  assert.deepEqual(restore(JSON.stringify(raw)), raw)
  assert.equal(arrange(l, frame, 'view').slots.length, 1)
})
test('corrupted and duplicate arrangements reset in isolation', () => {
  for (const raw of [
    '{',
    'null',
    '{}',
    JSON.stringify({
      version: 1,
      current: 'A',
      layouts: { A: { ...initial(), floats: [{ panel: 'tree', ...frame }] } },
    }),
  ]) {
    assert.deepEqual(restore(raw).layouts.Engineering, initial())
  }
})
