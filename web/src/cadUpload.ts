import type { Client } from './api'

async function checksum(data: Blob) {
  // Web Crypto requires one bounded buffer. Keep it out of the transfer loop.
  const hash = await crypto.subtle.digest('SHA-256', await data.arrayBuffer())
  return Array.from(new Uint8Array(hash), (v) => v.toString(16).padStart(2, '0')).join('')
}

type Channel = Pick<Client, 'prefs' | 'query' | 'sendCadChunk'>

export async function uploadCad(
  client: Channel,
  base: number,
  file: File,
  signal: AbortSignal,
  progress: (percent: number, stage: string) => void,
) {
  const format = /\.([a-z]+)$/i.exec(file.name)?.[1].toLowerCase()
  const limit = client.prefs.cadFile
  if (!format || !['step', 'stp', 'igs', 'iges', 'brep'].includes(format) || !file.size || file.size > limit)
    throw Error(`Choose a nonempty STEP, IGES or BREP file up to ${limit >> 20} MiB.`)
  const hash = await checksum(file)
  signal.throwIfAborted()
  // Wait for the ID even on cancellation so the reservation can be released.
  const { transfer, chunk } = await client.query<{ transfer: string; chunk: number }>(
    { op: 'begin-cad', base, format, checksum: hash, size: file.size },
    AbortSignal.timeout(45000),
  )
  try {
    if (!Number.isSafeInteger(chunk) || chunk <= 0) throw Error('Invalid transfer settings')
    for (let offset = 0; offset < file.size; offset += chunk) {
      signal.throwIfAborted()
      const block = file.slice(offset, offset + chunk)
      const next = await client.sendCadChunk(
        transfer,
        offset,
        await checksum(block),
        block,
        AbortSignal.any([signal, AbortSignal.timeout(45000)]),
      )
      if (next !== offset + block.size) throw Error('CAD upload offset mismatch')
      progress(Math.min(99, Math.floor((100 * next) / file.size)), 'Uploading source')
    }
    signal.throwIfAborted()
    progress(100, 'Verifying source')
    const result = await client.query<{ name: string; size: number }>(
      { op: 'publish-cad', transfer },
      AbortSignal.timeout(45000),
    )
    if (result.name !== hash + '.' + format || result.size !== file.size)
      throw Error('Asset integrity check failed')
    return result.name
  } catch (error) {
    // Unreachable peers also expire staging independently.
    await client.query({ op: 'abort-cad', transfer }, AbortSignal.timeout(5000)).catch(() => {})
    throw error
  }
}
