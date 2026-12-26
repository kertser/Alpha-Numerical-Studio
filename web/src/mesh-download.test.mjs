import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdtemp, writeFile, readFile, readdir, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import test from 'node:test'
import { publishDownload } from '../launch.mjs'

test('persist only run-addressed mesh exports with matching bytes in the private export directory', async (t) => {
  const folder = await mkdtemp(join(tmpdir(), 'studio-mesh-'))
  t.after(() => rm(folder, { recursive: true }))
  const source = join(folder, 'playwright')
  const bytes = Buffer.from('native artifact transport control')
  await writeFile(source, bytes)
  const digest = createHash('sha256').update(bytes).digest('hex')
  const name = '1'.repeat(32) + '-' + digest + '.npz'
  const save = (basename) =>
    publishDownload({ suggestedFilename: () => basename, path: async () => source }, folder)
  for (const bad of ['free.npz', '../' + name, name + '.exe', name.slice(1), name + '\n']) {
    await assert.rejects(save(bad), /Unsupported filename/)
  }
  await assert.rejects(save(name.replace(digest, '0'.repeat(64))), /integrity/)
  const one = await save(name)
  const two = await save(name)
  assert.notEqual(one, two)
  assert.deepEqual(await readFile(one), bytes)
  assert.equal((await readdir(join(folder, 'exports'))).length, 2)
})
