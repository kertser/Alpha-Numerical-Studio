import assert from 'node:assert/strict'
import {test} from 'node:test'
import {copyTitle} from './analysisTitle.ts'

test('copied queries retain the stem and a distinct suffix within the edit limit', () => {
  assert.equal(copyTitle('Flux · copy', ['Flux · copy', 'Flux · copy 2']), 'Flux · copy 3')
  const title = 'T'.repeat(72) + '𝛂 in K'
  const copy = copyTitle(title, [title])
  assert.equal(copy, 'T'.repeat(72) + ' · copy')
  assert.equal(copyTitle(copy, [copy]).length, 80)
})
