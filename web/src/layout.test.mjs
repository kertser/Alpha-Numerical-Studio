import { test } from 'node:test'
import assert from 'node:assert/strict'
import { compactPane, initial, restore, move, arrange, show, resize, analysisLayout } from './layout.ts'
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

import { redock, editLayout, travel } from './layout.ts'
test('return to a custom split and tab position after saving and restoring', () => {
  const layout = initial()
  move(layout, 'data', 'tree', 'below')
  move(layout, 'jobs', 'data')
  const before = structuredClone(layout)
  move(layout, 'jobs', null)
  move(layout, 'tree', null)
  const copy = restore(JSON.stringify({ version: 1, current: 'Desk', layouts: { Desk: layout } })).layouts
    .Desk
  assert.deepEqual(
    arrange(copy, frame)
      .slots.filter((s) => s.floating)
      .map((s) => s.active),
    ['jobs', 'tree'],
  )
  redock(copy, 'tree')
  redock(copy, 'jobs')
  assert.deepEqual(copy, before)
})
test('one undo per pointer gesture, reset recoverable, new edit drops redo', () => {
  const book = restore(null)
  let j = { book, past: [], future: [] }
  const drag = Symbol()
  for (const width of [0.3, 0.4, 0.55]) {
    const next = structuredClone(book)
    resize(next.layouts.Engineering, '', width)
    j = editLayout(j, next, drag)
  }
  assert.equal(j.past.length, 1)
  assert.equal(travel(j).book, book)
  assert.equal(travel(travel(j), true).book, j.book)
  assert.equal(travel(editLayout(j, book)).book, j.book)
  assert.deepEqual(editLayout(travel(j), j.book).future, [])
})

test('analysis temporarily shares the centre space and respects explicit splits', () => {
  const layout = initial()
  const height = l => arrange(l, frame).slots.find(s => s.active === 'data').rect.height
  assert.equal(analysisLayout(layout), layout)
  show(layout, 'data')
  const normal = height(layout)
  assert.ok(height(analysisLayout(layout)) >= 310)
  assert.equal(height(layout), normal)
  resize(layout, 'ba', .61)
  assert.equal(analysisLayout(layout), layout)
  resize(layout, 'ba', .72)
  move(layout, 'data', null)
  assert.equal(analysisLayout(layout), layout)
})

test('compact workspace retains the exposed tab on reopen and follows a floating or maximized pane', () => {
  const l = initial()
  show(l, 'help')
  const saved = structuredClone(l)
  assert.equal(compactPane(l, 'inspect'), 'help')
  assert.deepEqual(l, saved)
  show(l, 'inspect')
  assert.equal(compactPane(l, 'help'), 'inspect')
  l.hidden.push('inspect')
  assert.equal(compactPane(l, 'inspect'), 'history')
  move(l, 'data', null)
  assert.equal(compactPane(l, 'data'), 'data')
  l.max = 'view'
  assert.equal(compactPane(l, 'data'), 'view')
})
