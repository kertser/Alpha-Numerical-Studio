import { test } from 'node:test'
import assert from 'node:assert/strict'
import { key, slices, sweepCSV } from './sweepData.ts'

const measure = { name: 'Temperature · Domain mean', unit: 'K', value: 310 }
const axes = [{name:'bias',unit:'V'},{name:'length',unit:'m'}]
const point = (index,bias,length) => ({
  index, si:{bias,length}, status:'converged', parameters:{bias:String(bias),length:String(length)}, measures:[measure],
})
const points = [point(0,.02,.1), point(1,.01,.1), point(2,.01,.2),
  {index:3, status:'failed', parameters:{bias:'=2+2', length:'0.2'}, measures:[]}]

test('response slices only compare like dimensions and group fixed Cartesian values in SI', () => {
  const data = {mode:'cartesian',axes,points}
  const groups = slices(data,'bias',key(measure))
  assert.deepEqual(groups.map(g=>g.rows.map(r=>r.point.index)),[[1,0],[2]])
  assert.equal(groups[0].label,'length = 0.1 m')
  assert.deepEqual(slices(data,'bias',key({...measure,unit:'degC'})),[])
  assert.equal(slices({...data,mode:'paired'},'bias',key(measure))[0].repeated,true)
  assert.deepEqual(slices(data,'',key(measure))[0].rows.map(r=>r.coordinate),[1,2,3])
})

test('response CSV preserves failed attempts without a zero or executable expression', () => {
  const csv=sweepCSV({mode:'cartesian',axes,points},{study:'study',revision:3},measure,'project')
  assert.equal(csv.split('\r\n').length,5)
  assert.match(csv,/"failed","'=2\+2",,"0.2",,,$/)
})
