import { test } from 'node:test'
import assert from 'node:assert/strict'
import { sshArgs } from '../remote.mjs'
test('SSH binds only loopback with verified host identity and no injected command', () => {
  const args = sshArgs('me@compute', '/srv/Alpha Studio', '/srv/model', 30555)
  assert.equal(args[args.indexOf('-L') + 1], '127.0.0.1:30555:127.0.0.1:30555')
  assert.ok(args.includes('StrictHostKeyChecking=yes') && args.includes('ExitOnForwardFailure=yes'))
  assert.ok(
    args
      .at(-1)
      .includes("'/srv/Alpha Studio/review-studio.sh' --server-only '/srv/model' --forward-port 30555"),
  )
  for (const bad of ['-R', 'user@-x', 'test;cmd', 'x y'])
    assert.throws(() => sshArgs(bad, '/srv', '/app', 1234))
  for (const bad of ["'/etc", "/a'b", '/a\nb', '../relative', '/a;exit'])
    assert.throws(() => sshArgs('host', '/srv', bad, 1234))
})
