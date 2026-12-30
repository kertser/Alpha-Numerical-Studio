import assert from 'node:assert/strict'
import {test} from 'node:test'
import {tutorialAnalysis, tutorialAnalyses} from './tutorialAnalysis.ts'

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

test('electrostatics lessons distinguish a unit terminal mode from the imposed field', () => {
  const lesson = (id, name) => tutorialAnalysis(id, {fields: [{association:'point', name, components:[]}]}, 'run', 'archive', 1)
  assert.equal(lesson('capacitor', 'terminal_potential').spec.source.field, 'terminal_potential')
  assert.equal(lesson('bushing', 'terminal_potential'), undefined)
  const spec = lesson('bushing', 'potential').spec
  assert.equal(spec.count, 61)
  assert.deepEqual(spec.start_m, [.01, 0, 0])
  assert.deepEqual(spec.end_m, [.04, 0, 0])
})

test('linked analyses use the chosen archive and reject a different PDE dimension', () => {
  const solve = (id, field) => tutorialAnalyses(id, {fields: [{association: 'point', mesh: 'grid', hash: 'hash', ...field}]}, 'solve', 'vtu', 9)
  const scalar = {name: 'u', unit: '1', dimension: 2}
  const [integral, arc] = solve('drive-shaft', scalar)
  assert.equal(integral.spec.kind, 'integral')
  assert.equal(arc.spec.arc.radius_m, .0085)
  assert.equal(arc.spec.source.checksum, 'hash')
  assert.deepEqual(solve('drive-shaft', {...scalar, dimension: 3}), [])
  const [upper, lower] = solve('splitter', {name: 'velocity', components: ['x', 'y']})
  assert.equal(upper.spec.source.name, 'x')
  assert.equal(upper.spec.start_m[1], -lower.spec.end_m[1])
  assert.equal(upper.spec.end_m[1], -lower.spec.start_m[1])
})
