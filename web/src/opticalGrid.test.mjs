import { test } from 'node:test'
import assert from 'node:assert/strict'
import { coverage, sectionView, rayProfile, boundaryPower, integrateVoxels, opticalProfile, relativePower, gridSlice, initialOpticalView, restoreOpticalView } from './opticalGrid.ts'

test('orthogonal optical slices preserve the native voxel and C-order values', () => {
  const grid = { shape: [2, 3, 4], spacing_m: [0.1, 0.2, 0.4], origin_m: [-1, 0, 2] }
  for (const normal of [0, 1, 2]) {
    const s = gridSlice(grid, { ...initialOpticalView, normal, voxel: [1, 0, 2] })
    assert.deepEqual(s.locate(s.point[s.u], s.rows - s.point[s.v] - 1), [1, 0, 2])
    assert.equal(s.index(s.point), 14)
    assert.equal(s.locate(0, 0)[s.v], s.rows - 1)
    assert.deepEqual(s.centre(s.point), [-0.85, 0.1, 3])
  }
  assert.equal(restoreOpticalView({ ...initialOpticalView, band: 2 }, 2).band, null)
  assert.equal(restoreOpticalView({ ...initialOpticalView, normal: -1 }, 2).normal, 2)
})

test('detector selection respects the active trace and preserves a valid slice', () => {
  const saved = { ...initialOpticalView, band: 1, detector: 2 }
  assert.deepEqual(restoreOpticalView(saved, 2, 3), saved)
  const restored = restoreOpticalView(saved, 2, 2)
  assert.equal(restored.detector, undefined)
  assert.equal(restored.band, 1)
  assert.equal(relativePower(0.25, 0.4), 0.625)
  assert.equal(relativePower(1, 0.5), 2)
  assert.equal(relativePower(0, 0.5), 0)
  assert.equal(relativePower(0, 0), null)
})

test('voxel profile keeps physical centres and slab power uses the full voxel volume', () => {
  const grid = { shape: [2, 3, 4], spacing_m: [0.1, 0.2, 0.4], origin_m: [-1, 0, 2],
    mean: Array.from({ length: 24 }, (_, i) => i), standard_error: Array(24).fill(0.01),
    quantity: 'absorbed_power_density' }
  for (const normal of [0, 1, 2]) {
    const view = { ...initialOpticalView, normal, voxel: [1, 0, 2], profileAxis: normal }
    const profile = opticalProfile(grid, view)
    assert.equal(profile.samples[profile.active].value, 14)
    assert.equal(profile.samples[profile.active].coordinate, [-0.85, 0.1, 3][normal])
    assert.equal(profile.samples[1].value - profile.samples[0].value, [12, 4, 1][normal])
    const power = integrateVoxels(grid, view)
    assert.ok(Math.abs(power.slab - [210, 60, 72][normal] * .008) < 1e-12)
    assert.ok(Math.abs(power.total - 276 * .008) < 1e-12)
    assert.ok(Math.abs(power.voxel - 14 * .008) < 1e-12)
    assert.equal(integrateVoxels({ ...grid, quantity: 'fluence_rate' }, view), undefined)
  }
  assert.equal(opticalProfile({ ...grid, shape: [1, 1, 1] }, initialOpticalView), undefined)
})

test('face powers use area weighting across orthogonal triangles sharing a boundary', () => {
  const xyz = Float64Array.from([0,0,0, 1,0,0, 0,2,0, 0,0,0, 0,0,3, 0,2,0])
  const flux = Float64Array.from([1,1,1,3,3,3])
  const tri = Int32Array.from([0,1,2,3,4,5])
  const ids = Int32Array.from([9,9])
  assert.deepEqual(boundaryPower(xyz, flux, tri, ids), [{ id: 9, area: 4, power: 10 }])
  flux[3] = 1
  assert.throws(() => boundaryPower(xyz, flux, tri, ids), /triangle/)
})

test('saved rays use incoming direction, geometric distance and local post-event packet ratio', () => {
  const rows = rayProfile([[0,0,0,1], [3,4,0,.94], [3,4,2,.94], [3,4,0,0]])
  assert.deepEqual(rows.map(r => r.distance), [0,5,7,9])
  assert.deepEqual(rows.map(r => r.turn), [null,90,180,null])
  assert.deepEqual(rows.map(r => r.ratio), [null,.94,1,0])
  assert.deepEqual(rows[1].direction, [.6,.8,0])
  assert.equal(rows[0].direction, null)
  const repeat = rayProfile([[0,0,0,1], [0,0,0,1], [1,1,1,.25]])
  assert.equal(repeat[1].direction, null)
  assert.equal(repeat[1].turn, null)
  assert.equal(repeat[2].distance, Math.sqrt(3))
})


test('chemical amount uses its own section errors and restores spatial selection only', () => {
  const grid = { shape: [2,1,1], spacing_m: [1,1,.5], origin_m: [0,0,0], mean: [2,4],
    standard_error: [1,1], integral_se: { slices: [[.5,.5],[0],[0]], total: 0 },
    quantity: 'photochemical_amount_density' }
  const input = { ...initialOpticalView, normal: 0, voxel: [1,0,0], profileAxis: 0 }
  assert.deepEqual(sectionView(input), { normal: 0, voxel: [1,0,0], profileAxis: 0 })
  assert.equal(sectionView({ ...input, normal: -1 }), undefined)
  assert.equal(sectionView({ ...input, voxel: [NaN] }), undefined)
  assert.deepEqual(integrateVoxels(grid, input), {
    thickness: 1, voxel: 2, slab: 2, total: 3, error: { voxel: .5, slab: .5, total: 0 }
  })
})

test('exposure coverage includes exact ties, full grid voids and the selected physical plane', () => {
  const grid = { shape: [2, 2, 3], spacing_m: [1, 2, 3], origin_m: [0, 0, 0],
    mean: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11] }
  const view = { ...initialOpticalView, duration_s: 4.2, voxel: [1, 0, 2], threshold: 5 }
  for (const [normal, slice] of [[0, 1], [1, 3/6], [2, 3/4]])
    assert.deepEqual(coverage(grid, { ...view, normal }, 5), { total: 7/12, slice })
  assert.deepEqual(restoreOpticalView(view, 2), view)
  assert.equal(restoreOpticalView({ ...view, duration_s: -1 }, 2).threshold, undefined)
  assert.equal(restoreOpticalView({ ...view, threshold: Infinity }, 2).threshold, undefined)
})
