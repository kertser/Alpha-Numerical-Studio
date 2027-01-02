import {test} from 'node:test'
import assert from 'node:assert/strict'
import {outputGrids} from './outputGrid.ts'

test('output presets keep the solve grid while thinning spatial frames', () => {
  const grids = outputGrids('sampling',10,2)
  assert.deepEqual(grids.find(g => g.label === 'Compact'),
    {label:'Compact', interval:'(sampling)*4/2', frames:5, substeps:4})
  for (let count=1; count<=64; ++count) for (let sub=1; sub<=32; ++sub) {
    if (count*sub>512) continue
    const choices=outputGrids('sampling',count,sub)
    assert(choices.length)
    assert.equal(new Set(choices.map(o=>o.frames)).size,choices.length)
    for (const o of choices) {
      assert.equal(o.frames*o.substeps, count*sub)
      assert(o.substeps<=32 && o.frames<=64 && Number.isInteger(o.frames))
    }
  }
})
