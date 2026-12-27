import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import test from 'node:test'
import { uploadCad } from './cadUpload.ts'

const hash = (bytes) => createHash('sha256').update(bytes).digest('hex')

test('CAD policy rejects unsupported, empty and oversized files before reading or sending', async () => {
  const client = { prefs: { cadFile: 1 << 20 } }
  for (const file of [
    { name: 'model.step', size: 0 },
    { name: 'model.step', size: 1048577 },
    { name: 'model.step.js', size: 1 },
  ]) {
    await assert.rejects(
      uploadCad(client, 1, file, new AbortController().signal, () => {}),
      /1 MiB/,
    )
  }
})

test('CAD cancellation, interruption and wrong offsets abort the stage without publication', async () => {
  for (const mode of ['cancel', 'offset', 'disconnect']) {
    const controller = new AbortController()
    const calls = []
    const client = {
      prefs: { cadFile: 1 << 20 },
      query: async (cmd) => {
        calls.push(cmd.op)
        return { transfer: 'stage', chunk: 3 }
      },
      sendCadChunk: async (transfer, offset, digest, blob) => {
        calls.push('chunk')
        assert.equal(transfer, 'stage')
        assert.equal(offset, 0)
        assert.equal(await blob.text(), 'abc')
        assert.equal(digest, hash('abc'))
        if (mode === 'disconnect') throw TypeError('offline')
        if (mode === 'cancel') controller.abort()
        return mode === 'offset' ? 2 : 3
      },
    }
    await assert.rejects(uploadCad(client, 1, new File(['abcdef'], 'part.Step'), controller.signal, () => {}))
    assert.deepEqual(calls, ['begin-cad', 'chunk', 'abort-cad'])
  }
})

test('CAD uses complete and per-block hashes, acknowledged progress and a matching receipt', async () => {
  const bytes = Buffer.alloc(2 * 1024 ** 2 + 1, 42)
  const expected = hash(bytes) + '.step'
  const progress = []
  let offset = 0
  const client = {
    prefs: { cadFile: 32 << 20 },
    query: async (cmd) => {
      if (cmd.op === 'begin-cad') {
        assert.equal(cmd.checksum, hash(bytes))
        assert.equal(cmd.base, 3)
        assert.equal(cmd.size, bytes.length)
        return { transfer: 'stage', chunk: 512 << 10 }
      }
      assert.equal(cmd.op, 'publish-cad')
      assert.equal(offset, bytes.length)
      return { name: expected, size: offset }
    },
    sendCadChunk: async (transfer, index, digest, block) => {
      assert.equal(index, offset)
      offset += block.size
      assert.equal(digest, hash(bytes.subarray(index, offset)))
      return offset
    },
  }
  const result = await uploadCad(
    client,
    3,
    new File([bytes], 'source.STEP'),
    new AbortController().signal,
    (v) => progress.push(v),
  )
  assert.equal(result, expected)
  assert.deepEqual(progress, [24, 49, 74, 99, 99, 100])
})
