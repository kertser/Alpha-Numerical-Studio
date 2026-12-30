import assert from 'node:assert/strict'
import {test} from 'node:test'
import {tutorialAnalysis} from './tutorialAnalysis.ts'

test('a tutorial plot takes its source only from a compatible selected solution', () => {
  const native = {name: 'displacement', association: 'point', components: ['x', 'y'], hash: 'checksum', mesh: 'mesh'}
  const lesson = (overrides, axis) => tutorialAnalysis('bracket', {fields:[{...native, ...overrides}]}, 'run', 'archive', 42, axis)
  assert.deepEqual(lesson().spec.source, {run: 'run', artifact: 'archive', revision: 42, field: 'displacement',
    mesh: 'mesh', checksum: 'checksum', name: 'y', derived: false, frame: undefined})
  assert.equal(lesson({association: 'cell'}), undefined)
  assert.equal(lesson({name: 'stress'}), undefined)
  assert.equal(lesson({components: ['x']}), undefined)
  assert.equal(lesson({}, 'time'), undefined)
  assert.equal(tutorialAnalysis('__proto__', {}, 'run', 'archive', 42), undefined)
})
