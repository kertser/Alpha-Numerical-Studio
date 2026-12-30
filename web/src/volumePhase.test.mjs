import assert from 'node:assert/strict'
import test from 'node:test'
import { angularDensity, initialPhase, phaseInput } from './volumePhase.ts'

test('linear phase densities integrate exactly over solid angle on uneven cosine grids', () => {
  const table = [-1, -.4, .75, 1].map(mu => [mu, (1+.6*mu)/(4*Math.PI)])
  const draft = initialPhase({ law: 'tabulated', table })
  const result = angularDensity(draft.text)
  assert.ok(Math.abs(result.total - 1) < 1e-14)
  assert.ok(Math.abs(result.mean - .2) < 1e-14)
  assert.deepEqual(phaseInput(draft), { law: 'tabulated', table })
  assert.deepEqual(phaseInput({ ...draft, law: 'Rayleigh' }), { law: 'Rayleigh' })
  assert.equal(phaseInput({ ...draft, law: 'auto' }), undefined)
})

test('reject ambiguous or unnormalised phase data without changing the rows', () => {
  for (const text of ['-1 1\n1 1', '-1 0\n1 0', '0 1\n1 1', '-1,-.5\n1,1', '-1 1\n-1 2\n1 3',
    '-1 1\n1 0xff', '-1 0 1\n1 0 1', '-1 1\n1 NaN']) {
    const draft = { law: 'tabulated', text }
    assert.throws(() => phaseInput(draft))
    assert.equal(draft.text, text)
  }
})
