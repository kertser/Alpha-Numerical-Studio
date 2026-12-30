import assert from 'node:assert/strict'
import test from 'node:test'
import { projectFaces } from './faceMap.ts'

test('frontmost archived boundary is picked from either side irrespective of winding or ordering', () => {
  const mesh = {
    points: [-2, 1].flatMap(y => [[-1,y,-1],[1,y,-1],[0,y,1]]),
    faces: [[2,0,1,2],[98,5,4,3]],
  }
  for (const [azimuth, id] of [[0,2], [Math.PI,98]]) {
    for (const faces of [mesh.faces, mesh.faces.toReversed()]) {
      const { ids } = projectFaces({ ...mesh, faces }, { azimuth, elevation: 0 }, 100, 50)
      assert.equal(ids[25*100+50],id)
      assert.equal(ids[0],0)
      assert.deepEqual(new Set(ids), new Set([0,id]))
    }
  }
})
