import assert from 'node:assert/strict'
import test from 'node:test'
import { crc32 } from 'node:zlib'
import { animatedPng } from './animationPng.ts'

const png = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFgAI/ScLttAAAAABJRU5ErkJggg==',
  'base64',
)

test('animated PNG preserves dwell, sequence and embedded source for finite and looping exports', async () => {
  for (const loop of [false, true]) {
    const blob = animatedPng([png, png], 500, loop, 'µm')
    const bytes = Buffer.from(await blob.arrayBuffer())
    const names = [],
      sequence = []
    for (let i = 8; i < bytes.length;) {
      const length = bytes.readUInt32BE(i)
      const name = bytes.toString('ascii', i + 4, i + 8)
      const data = bytes.subarray(i + 8, i + 8 + length)
      assert.equal(crc32(bytes.subarray(i + 4, i + 8 + length)), bytes.readUInt32BE(i + 8 + length))
      if (name === 'acTL') assert.deepEqual([data.readUInt32BE(), data.readUInt32BE(4)], [2, loop ? 0 : 1])
      if (name === 'iTXt') assert.equal(data.toString(), 'Source\0\0\0\0\0µm')
      if (name === 'fcTL' || name === 'fdAT') sequence.push(data.readUInt32BE())
      if (name === 'fcTL') assert.deepEqual([data.readUInt16BE(20), data.readUInt16BE(22)], [500, 1000])
      names.push(name)
      i += length + 12
    }
    assert.deepEqual(names, ['IHDR', 'iTXt', 'acTL', 'fcTL', 'IDAT', 'fcTL', 'fdAT', 'IEND'])
    assert.deepEqual(sequence, [0, 1, 2])
  }
})
test('incomplete or resized frames cannot become a partial download', () => {
  const resized = Buffer.from(png)
  resized[19] = 2
  assert.throws(() => animatedPng([png, resized], 100, false, ''), /size/)
  assert.throws(() => animatedPng([png, png.subarray(0, -1)], 100, false, ''), /Truncated/)
  assert.throws(() => animatedPng([png], 100, false, ''), /count/)
})
