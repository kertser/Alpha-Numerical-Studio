// Regenerate the Windows shell icon from the shared vector, including small
// native sizes so Explorer need not scale the largest bitmap.
import { chromium } from 'playwright'
import { readFile, writeFile } from 'node:fs/promises'
const base = new URL('./public/identity/', import.meta.url)
const svg = await readFile(new URL('studio.svg', base))
const sizes = [16, 24, 32, 48, 64, 128, 256]
const directory = Buffer.alloc(6 + 16 * sizes.length)
directory.writeUInt16LE(1, 2)
directory.writeUInt16LE(sizes.length, 4)
let offset = directory.length
const images = []
const browser = await chromium.launch({ headless: false, chromiumSandbox: true })
try {
  const page = await browser.newPage()
  await page.setContent(
    '<style>html,body{margin:0;background:transparent}img{display:block}</style><img src="data:image/svg+xml;base64,' +
      svg.toString('base64') +
      '">',
  )
  for (const [index, size] of sizes.entries()) {
    const icon = page.locator('img')
    await icon.evaluate((e, s) => (e.width = s), size)
    const png = await icon.screenshot({ omitBackground: true })
    const at = 6 + 16 * index
    directory[at] = directory[at + 1] = size % 256
    directory.writeUInt16LE(1, at + 4)
    directory.writeUInt16LE(32, at + 6)
    directory.writeUInt32LE(png.length, at + 8)
    directory.writeUInt32LE(offset, at + 12)
    images.push(png)
    offset += png.length
  }
  await writeFile(new URL('studio.ico', base), Buffer.concat([directory, ...images]))
} finally {
  await browser.close()
}
