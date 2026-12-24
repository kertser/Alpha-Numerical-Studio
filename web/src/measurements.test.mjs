import assert from 'node:assert/strict'
import { test } from 'node:test'
import { quantity, domainTable, tuple } from './measurements.ts'

test('coordinate tuples and engineering units never round exported source measures', () => {
  const b = {
    project: 'abc',
    revision: 4,
    component: 'cad',
    target: 'geom',
    build: 'build',
    topology: 'topo',
    kernel: '4.15.2',
    final: true,
    dimension: 3,
    scale: 0.001,
    unit: 'mm',
    entities: {
      domain: [
        { owners: ['x', 'y'], measure: 9.91999999999999e-7, bounds: [0, 0, 0, 10, 10, 10], down: [3, 4] },
      ],
    },
  }
  assert.equal(tuple([0, 1, 2], String), '(0, 1, 2)')
  assert.equal(
    quantity(b.entities.domain[0].measure, b, 3, (n) => n.toPrecision(3)),
    '992 mm³',
  )
  const csv = domainTable(b, [1])
  assert.match(csv, /volume_m3,coordinate_unit/)
  assert.ok(
    csv.includes(
      'abc,4,cad,geom,build,topo,4.15.2,final,1,x|y,' +
        b.entities.domain[0].measure +
        ',mm,0,0,0,10,10,10,3|4',
    ),
  )
})
