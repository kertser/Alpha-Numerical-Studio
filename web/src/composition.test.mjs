import test from 'node:test'
import assert from 'node:assert/strict'
import { composition } from './composition.ts'
test('roles, profiles and shared inputs are links over unchanged history', () => {
  const node = (node, kind, operands = {}, parent = 'geom') => ({ node, kind, parent, operands })
  const history = [
    node('plate', 'block'),
    node('wp', 'plane'),
    node('circle', 'circle', {}, 'wp'),
    node('pin', 'geom.extrude', { input: ['wp'] }),
    node('cut', 'geom.difference', { input: ['plate'], tools: ['pin'] }),
    node('join', 'geom.union', { input: ['pin', 'cut'] }),
  ]
  const { parent, refs, roles } = composition(history)
  assert.deepEqual([...parent.values()], ['cut', 'pin', 'wp', 'cut', 'join', 'geom'])
  assert.deepEqual(refs.get('join'), [history[3]])
  assert.equal(roles.get('cutpin'), 'Tool')
  assert.equal(roles.get('cutplate'), 'Base')
  assert.equal(roles.get('pinwp'), 'Profile')
  assert.equal(history[0].parent, 'geom')
})
