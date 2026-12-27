import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readdirSync } from 'node:fs'
import { dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

test('module names stay unambiguous on case-insensitive filesystems', () => {
  const names = new Map()
  for (const file of readdirSync(dirname(fileURLToPath(import.meta.url)), { recursive: true })) {
    if (!/\.[cm]?[jt]sx?$/i.test(file)) continue
    const key = file.replace(/\.[^.]+$/, '').normalize('NFC').toLowerCase()
    assert.ok(!names.has(key), names.get(key) + ' conflicts with ' + file)
    names.set(key, file)
  }
})
