// Run against an owner-created blank disposable CAD project on the SSH host.
import { chromium } from 'playwright'
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { localPage } from './launch.mjs'
import { tunnel } from './remote.mjs'

const [server, checkout, project, source, out] = process.argv.slice(2)
const data = readFileSync(source)
assert(data.length > 2 * 1024 ** 2)
const sha256 = createHash('sha256').update(data).digest('hex')
mkdirSync(out, { recursive: true })
const host = await tunnel(server, checkout, project)
let browser, page
try {
  browser = await chromium.launch({
    chromiumSandbox: true,
    headless: true,
    args: ['--use-angle=swiftshader'],
  })
  page = await localPage(browser, host, { software: true, viewport: { width: 1536, height: 990 } })
  page.setDefaultTimeout(60000)
  const errors = []
  const httpFailures = []
  page.on('response', (r) => {
    if (r.status() >= 400) httpFailures.push({ status: r.status(), route: new URL(r.url()).pathname })
  })
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto(host.origin)
  const footer = page.locator('footer')
  await footer.getByText(/Remote · SSH · r1 saved/).waitFor()
  const click = (name) => page.getByRole('button', { name, exact: true }).first().click()
  const shot = (name) => page.screenshot({ path: join(out, name + '.png') })
  await page.locator('.mainCommands').getByText('Project', { exact: true }).click()
  await page.locator('.commandMenu [data-command="wizard"]').click()
  await click('Add 3D component')
  await footer.getByText(/r2 saved/).waitFor()
  await page.locator('[data-tag="geom1"]').click()
  await page.locator('#cad-unit').selectOption('mm')
  await click('Apply changes')
  await footer.getByText(/r3 saved/).waitFor()
  await page.locator('[data-tag="geom1"]').click()
  await page.locator('[data-kind="geom.import"]').click()
  const picker = page.locator('#cad-file')
  const command = (op) =>
    page.waitForResponse((r) => r.url().endsWith('/v1/command') && r.request().postDataJSON()?.op === op)
  const binary = host.origin + '/v1/cad-chunk'
  // Delay the second block so a human-paced click can cancel after one real acknowledgement.
  let blocks = 0
  let release
  const gate = new Promise((done) => {
    release = done
  })
  await page.route(binary, async (route) => {
    if (++blocks === 2) await gate
    await route.fallback()
  })
  await picker.setInputFiles(source)
  await footer.getByText(/uploading CAD · [1-9]\d*%/).waitFor()
  const progress = await footer.locator('.connected').innerText()
  await shot('upload')
  const abort = command('abort-cad')
  await click('Cancel upload')
  release()
  assert.deepEqual(await (await abort).json(), { aborted: true })
  await footer.getByText(/r3 saved/).waitFor()
  await page.unroute(binary)
  const acknowledgements = []
  page.on('response', (r) => {
    if (r.url() === binary && r.ok()) acknowledgements.push(r.json())
  })
  const publish = command('publish-cad')
  const started = performance.now()
  await picker.setInputFiles(source)
  const receipt = await (await publish).json()
  const uploadMs = Math.round(performance.now() - started)
  assert.deepEqual(receipt, { name: sha256 + '.step', size: data.length })
  const offsets = (await Promise.all(acknowledgements)).map((a) => a.offset)
  assert.equal(offsets.at(-1), data.length)
  assert(offsets.every((n, i) => n > (offsets[i - 1] || 0)))
  await click('Add feature')
  await footer.getByText(/r4 saved/).waitFor()
  const download = page.waitForEvent('download')
  await click('Download original')
  assert.deepEqual(readFileSync(await (await download).path()), data)
  async function build() {
    const result = command('construct')
    await click('Build all · F8')
    const scene = await (await result).json()
    assert.equal(scene.imports?.[0]?.asset, receipt.name, scene.error)
    assert.equal(scene.imports[0].bodies, 1)
    await page.locator('.caption').filter({ hasText: 'r4 ' }).waitFor({ timeout: 90000 })
    return scene
  }
  const scene = await build()
  await shot('import')
  await page.reload()
  await footer.getByText(/r4 saved/).waitFor()
  const second = await build()
  assert.equal(second.topology, scene.topology)
  assert.deepEqual(second.imports, scene.imports)
  assert.deepEqual(errors, [])
  const report = {
    browser: browser.version(),
    renderer: 'SwiftShader',
    remote: true,
    progress,
    cancelConfirmed: true,
    uploadMs,
    offsets,
    receipt,
    downloadIdentical: true,
    kernel: scene.kernel,
    revision: scene.revision,
    import: scene.imports[0],
    topology: scene.topology,
    reloadBuildIdentical: true,
    errors,
    httpFailures,
  }
  writeFileSync(join(out, 'cad-upload.json'), JSON.stringify(report, null, 2) + '\n')
  console.log(report)
} catch (error) {
  if (page) {
    console.error((await page.locator('body').innerText()).slice(-1800))
    await page.screenshot({ path: join(out, 'failure.png') })
  }
  throw error
} finally {
  host.close()
  await browser?.close()
}
