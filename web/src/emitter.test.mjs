import assert from 'node:assert/strict'
import test from 'node:test'
import { emitter, regionView } from './emitter.ts'

function draft() {
  return Object.fromEntries(['position','edge_u','edge_v','edge_w','direction'].flatMap(key =>
    ['x','y','z'].map(axis => [key+'_'+axis, '0'])))
}
test('emitter geometry follows explicit and editing units without treating an expression as a number', () => {
  const values = { ...draft(), edge_u_x: '40[mm]', edge_u_y: '3', position_z: 'height', direction_x: '-2' }
  const units = { edge_u_y: 'cm' }
  assert.equal(emitter(values, units, true), undefined)
  const saved = { fields: { ...values }, evaluated: { position_z: { si: .003 } } }
  const line = emitter(values, units, true, saved)
  assert.equal(line.measure, .05)
  assert.deepEqual(line.centre, [.02,.015,.003])
  assert.deepEqual(line.axis, [-1,0,0])
  assert.equal(regionView(line, 'YZ').tip, undefined)
  assert.equal(emitter({ ...values, position_z: 'height/2' }, units, true, saved), undefined)
})
test('zero, oblique and dependent edges give a point, a parallelogram or a warning', () => {
  const values = draft()
  assert.equal(emitter(values, {}, false).corners.length, 1)
  Object.assign(values, { edge_u_x: '3', edge_u_y: '4', edge_v_z: '-2' })
  const plane = emitter(values, {}, true)
  assert.equal(plane.measure, 10)
  assert.equal(plane.axis, undefined)
  assert.equal(plane.dependent, false)
  assert.equal(emitter({ ...values, edge_w_z: '1' }, {}, false).dependent, true)
  assert.equal(emitter({ ...values, edge_w_x: '2' }, {}, false).measure, 16)
})
