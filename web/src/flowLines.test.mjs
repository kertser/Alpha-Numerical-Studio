import { test } from 'node:test'
import assert from 'node:assert/strict'
import { seedAxis, sectionFlow, sectionBasis, flowLines, initialFlow as base } from './flowLines.ts'
import { restoreAppearance } from './resultView.ts'

const initialFlow = { ...base, density: 12 }
const xy = new Float64Array([0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 1, 0])
const cells = new Int32Array([0, 1, 2, 1, 3, 2])
const u = new Float64Array([1, 0, 1, 0, 1, 0, 1, 0])
test('constant flow crosses the diagonal in both directions and stops at a wall', () => {
  const { count, coordinates, plane } = flowLines(xy, cells, u, initialFlow)
  assert.equal(plane, 0.1)
  assert.equal(count, 12)
  const exits = new Set()
  for (let i = 0; i < coordinates.length; i += 6) {
    const [x, y, , xx, yy] = coordinates.slice(i, i + 6)
    assert(x >= -1e-8 && xx <= 1 + 1e-8)
    if (xx > 0.998 && yy === y) exits.add(Math.round(24 * y))
  }
  assert.deepEqual([...exits], [1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23])
  const first = flowLines(xy, cells.slice(0, 3), u, initialFlow)
  for (let i = 0; i < first.coordinates.length; i += 6) {
    const [x, y, , xx, yy] = first.coordinates.slice(i, i + 6)
    if (yy === y) assert(x + y <= 1 + 1e-8 && xx + yy <= 1 + 1e-8)
  }
})
test('rigid rotation preserves streamline radius, independently of speed scaling', () => {
  const v = new Float64Array([0.5, -0.5, 0.5, 0.5, -0.5, -0.5, -0.5, 0.5])
  const opts = { ...initialFlow, axis: 1, station: 50 }
  const { coordinates } = flowLines(xy, cells, v, opts)
  assert(coordinates.length > 10000)
  for (let i = 0; i < coordinates.length; i += 6) {
    const [x, y, , xx, yy] = coordinates.slice(i, i + 6)
    if (Math.hypot(xx - x, yy - y) > 0.002) continue // direction marker
    const r = Math.hypot(xx - 0.5, yy - 0.5)
    assert(Math.abs(Math.round(r * 24) - r * 24) < 0.001)
  }
  assert.deepEqual(
    coordinates,
    flowLines(
      xy,
      cells,
      v.map((x) => 2 * x),
      opts,
    ).coordinates,
  )
})
test('grid arrows point with the velocity and suppress zero speed', () => {
  const cfg = { ...initialFlow, mode: 'arrows' }
  assert.equal(
    flowLines(
      xy,
      cells,
      u.map(() => 0),
      cfg,
    ).count,
    0,
  )
  const { coordinates: c, peak } = flowLines(xy, cells, u, cfg)
  assert.equal(peak, 1)
  for (let i = 0; i < c.length; i += 18) {
    assert(c[i + 3] > c[i])
    assert.equal(c[i + 1], c[i + 4])
  }
  assert.deepEqual(restoreAppearance({ style: { flow: cfg } }).style.flow, cfg)
  assert.equal(restoreAppearance({ style: { flow: { ...cfg, density: 500 } } }).style.flow, undefined)
})

test('tilted streamlines stay on the cut, ignore outline vertices and suppress purely normal flow', () => {
  const normal = [1, -2, 3]
  const { u, v, n } = sectionBasis(normal)
  const xyz = new Float64Array(15), uvw = new Float64Array(15)
  const amplitude = new Float64Array([2, 4, 6, 8, -10])
  for (let j = 0; j < 4; j++)
    for (let k = 0; k < 3; k++) {
      xyz[3*j+k] = 2*n[k] + (j%2)*u[k] + Math.floor(j/2)*v[k]
      uvw[3*j+k] = 7*n[k] + 2*u[k]
    }
  xyz.set([200, 400, 500], 12)
  for (const mode of ['arrows', 'streamlines']) {
    const result = sectionFlow(xyz, cells, uvw, { ...initialFlow, mode }, amplitude, normal)
    assert.ok(Math.abs(result.peak-2) < 1e-12 && result.count > 0)
    assert.ok(result.samples.length && result.samples.every(v => v >= 1.999 && v <= 8.001))
    const points = result.coordinates
    for (let i = 0; i < points.length; i+=3)
      assert.ok(Math.abs(n[0]*points[i] + n[1]*points[i+1] + n[2]*points[i+2]-2) < 1e-10)
  }
  for (let i = 0; i < 4; i++) uvw.set(normal, i*3)
  assert.equal(sectionFlow(xyz, cells, uvw, initialFlow, amplitude, normal).count, 0)
})

test('seed line crosses the field even on a rotated cut with opposing streams', () => {
  assert.equal(seedAxis(xy, cells, u), 0)
  assert.equal(seedAxis(xy, cells, new Float64Array([0,1,0,-1,0,1,0,-1])), 1)
  assert.equal(seedAxis(xy, cells, new Float64Array(8)), undefined)
  const xz = new Float64Array([0,0,0, 1,0,0, 0,0,1, 1,0,1, 0,0,2])
  const velocity = new Float64Array([1,0,0, 1,0,0, 1,0,0, 1,0,0, 0,0,999])
  const normal = [0,1,0]
  const axis = seedAxis(xz, cells, velocity, normal)
  assert.equal(axis, 1)
  const lines = sectionFlow(xz, cells, velocity, {...initialFlow, axis}, new Float64Array(5), normal)
  const exits = new Set()
  for (let i = 0; i < lines.coordinates.length; i += 6) {
    const [,,z,x,,zz] = lines.coordinates.slice(i,i+6)
    if (x > .998 && z === zz) exits.add(Math.round(24*z))
  }
  assert.equal(exits.size, 12)
})

test('field lines stop on their own side of a sign reversal between mesh nodes', () => {
  const zero = .381
  const source = new Float64Array([-zero,0,1-zero,0,-zero,0,1-zero,0])
  const {coordinates, count} = flowLines(xy, cells, source, initialFlow)
  assert.equal(count, 12)
  assert(coordinates.length < 12 * 6 * 300)
  for (let i = 0; i < coordinates.length; i += 3) assert(coordinates[i] < zero)
})
