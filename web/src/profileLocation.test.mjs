import { test } from 'node:test'
import assert from 'node:assert/strict'
import { profileLocation } from './profileLocation.ts'

test('profile coordinates use physical archived extents in metres, including offsets', () => {
  const box = [[1, -3, 0], [4, 5, 0]]
  const line = profileLocation(box, 'line')
  assert.deepEqual(line.start_m, [2.5, -3, 0])
  assert.deepEqual(line.end_m, [2.5, 5, 0])
  const circle = profileLocation(box, 'arc')
  assert.deepEqual(circle.start_m, [2.5, 1, 0])
  assert.equal(circle.arc.plane, 'xy')
  assert.equal(circle.arc.radius_m, .75)
  assert.equal(profileLocation([[0,0,0],[6,1,4]],'arc').arc.plane, 'zx')
  assert.equal(profileLocation([[0,0,0],[1,6,4]],'arc').arc.plane, 'yz')
  assert.equal(profileLocation([[0,0,0],[6,0,0]],'arc'), undefined)
})
