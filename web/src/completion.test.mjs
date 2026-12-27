import assert from 'node:assert/strict'
import test from 'node:test'
import { completion } from './completion.ts'
test('whole value and caret commands do not join literals to symbols', () => {
  for (const v of ['1', '-2.5e-3[mm]', 'previous']) {
    assert.equal(completion(v, v.length, v.length, 'depth', true).value, 'depth')
  }
  assert.equal(completion('1', 1, 1, 'depth').value, 'depth')
  assert.equal(completion('2*(depOld+3)', 6, 6, 'depth').value, '2*(depth+3)')
  assert.deepEqual(completion('a + sq(x)', 6, 6, 'sqrt()'), { value: 'a + sqrt(x)', caret: 9 })
  assert.deepEqual(completion('a+(x*2)', 3, 6, 'sin()'), { value: 'a+(sin())', caret: 7 })
})
