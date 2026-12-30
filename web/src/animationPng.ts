import { transfer } from './colors.ts'
import type { Frame } from './scene'

// Full-frame APNG, source replacement, no disposal. Reuse each browser-encoded
// PNG's deflate stream so no pixels are interpolated between simulation states.
const numbers = (...values: number[]) => {
  const bytes = new Uint8Array(4 * values.length)
  const view = new DataView(bytes.buffer)
  values.forEach((value, i) => view.setUint32(i * 4, value))
  return bytes
}

const crcTable = Uint32Array.from({ length: 256 }, (_, n) => {
  for (let i = 0; i < 8; i++) n = (n >>> 1) ^ (n & 1 ? 0xedb88320 : 0)
  return n
})

function chunk(name: string, ...parts: Uint8Array[]) {
  const length = parts.reduce((n, part) => n + part.length, 0)
  const bytes = new Uint8Array(length + 12)
  bytes.set(numbers(length))
  bytes.set(new TextEncoder().encode(name), 4)
  let end = 8
  for (const part of parts) {
    bytes.set(part, end)
    end += part.length
  }
  let checksum = 0xffffffff
  for (let i = 4; i < end; i++) checksum = crcTable[(checksum ^ bytes[i]) & 255] ^ (checksum >>> 8)
  bytes.set(numbers(~checksum), end)
  return bytes
}

export function animatedPng(images: Uint8Array[], delay: number, repeat: boolean, source: string) {
  if (images.length < 2 || !Number.isInteger(delay) || delay < 1 || delay > 65535)
    throw Error('Invalid animation duration or frame count.')
  const signature = new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10])
  const output: BlobPart[] = [signature]
  let sequence = 0
  const header = images[0].slice(16, 29)
  if (header[8] !== 8 || ![2, 6].includes(header[9])) throw Error('Unsupported PNG format.')
  output.push(chunk('IHDR', header))
  output.push(chunk('iTXt', new TextEncoder().encode('Source\0\0\0\0\0' + source)))
  output.push(chunk('acTL', numbers(images.length, repeat ? 0 : 1)))
  for (const [index, image] of images.entries()) {
    if (!signature.every((value, i) => image[i] === value)) throw Error('Invalid PNG signature.')
    if (!header.every((value, i) => image[16 + i] === value))
      throw Error('View changed size. Restart export.')
    output.push(
      chunk(
        'fcTL',
        numbers(sequence++),
        header.subarray(0, 8),
        numbers(0, 0),
        new Uint8Array([delay >> 8, delay & 255, 3, 232, 0, 0]),
      ),
    )
    const view = new DataView(image.buffer, image.byteOffset, image.byteLength)
    let found = false,
      ended = false
    for (let offset = 8; offset + 12 <= image.length;) {
      const size = view.getUint32(offset)
      if (offset + 12 + size > image.length) throw Error('Truncated PNG.')
      if (view.getUint32(offset + 4) === 0x49454e44 && size === 0 && offset + 12 === image.length)
        ended = true
      if (view.getUint32(offset + 4) === 0x49444154) {
        found = true
        const data = image.subarray(offset + 8, offset + 8 + size)
        output.push(index === 0 ? chunk('IDAT', data) : chunk('fdAT', numbers(sequence++), data))
      }
      offset += size + 12
    }
    if (!ended) throw Error('Truncated PNG.')
    if (!found) throw Error('Missing image data.')
  }
  output.push(chunk('IEND'))
  return new Blob(output, { type: 'image/png' })
}

export async function labelledFrame(frame: Frame, title: string, unit: string, axis: string) {
  const scale = frame.scalar
  if (!scale || !frame.png) throw Error('The renderer did not provide a scalar frame.')
  const image = await createImageBitmap(frame.png)
  const width = Math.max(480, image.width)
  const canvas = new OffscreenCanvas(width, image.height + 84)
  const ctx = canvas.getContext('2d')
  if (!ctx) {
    image.close()
    throw Error('Could not prepare the export canvas.')
  }
  ctx.fillStyle = '#edeff4'
  ctx.fillRect(0, 0, width, canvas.height)
  ctx.drawImage(image, Math.floor((width - image.width) / 2), 36)
  image.close()
  ctx.fillStyle = '#162b40'
  ctx.fillRect(0, 0, width, 36)
  ctx.fillStyle = '#fff'
  ctx.font = 'bold 14px sans-serif'
  ctx.fillText(title, 12, 23, width - 190)
  ctx.textAlign = 'right'
  ctx.fillText(axis, width - 12, 23, 158)
  const gradient = ctx.createLinearGradient(15, 0, width - 15, 0)
  for (const stop of transfer(scale.palette, scale.center, scale.minimum, scale.maximum).stops)
    gradient.addColorStop(stop.t, stop.color)
  ctx.fillStyle = gradient
  ctx.fillRect(15, canvas.height - 40, width - 30, 10)
  ctx.fillStyle = '#162b40'
  ctx.fillText(String(Number(scale.maximum.toPrecision(6))), width - 15, canvas.height - 10)
  ctx.textAlign = 'left'
  ctx.fillText(String(Number(scale.minimum.toPrecision(6))), 15, canvas.height - 10)
  ctx.textAlign = 'center'
  ctx.fillText(unit, width / 2, canvas.height - 10)
  return new Uint8Array(await (await canvas.convertToBlob({ type: 'image/png' })).arrayBuffer())
}
