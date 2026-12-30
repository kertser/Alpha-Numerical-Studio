import { test } from 'node:test'
import assert from 'node:assert/strict'
import { compareField } from './resultView.ts'

const cut = { normal: [0, 0, 1], position: .38, contours: 6, outline: true }
const quantity = { configuration: 'undeformed', selection: 'all domains', study: 'stationary', frame: 0 }
const source = { mesh_hash: 'mesh', quantity: { ...quantity, field: 'pressure' } }
const layer = { project: 'p', artifact: 'a', revision: 3, run: 'r', source }
const flow = { mode: 'arrows', density: 12 }
const saved = { layer: { ...layer, cut }, style: { limits: [10, 20], centerK: 14, flow }, camera: { scale: .2 } }
const next = { ...layer, source: { ...source, quantity: { ...quantity, field: 'nodal', unit: '1/s' } } }

test('field comparison carries spatial context without copying the old scalar scale', () => {
  const view = compareField(saved, next)
  assert.equal(view.layer.source, next.source)
  assert.equal(view.layer.cut, cut)
  assert.equal(view.camera, saved.camera)
  assert.equal(view.style.flow, flow)
  assert.equal(view.style.limits, undefined)
  assert.equal(view.style.centerK, undefined)
})

test('a new mesh, selection, frame or transformation starts its own view', () => {
  for (const change of [{ run: 's' }, { project:'p2' }, { revision: 4 }, { artifact:'b' },
    { source: { ...source, mesh_hash:'other' } }, { cut }, { mirrored: true }, { deformation: {} }])
    assert.equal(compareField(saved, { ...next, ...change }), undefined)
  for (const change of [{ selection: 'domain 2' }, { frame: 1 }, { configuration: 'moving' }])
    assert.equal(compareField(saved, { ...next, source: { ...source, quantity: { ...quantity, ...change } } }), undefined)
  assert.equal(compareField({ ...saved, layer: { ...layer, cut: { ...cut, level: 0 } } }, next), undefined)
})
