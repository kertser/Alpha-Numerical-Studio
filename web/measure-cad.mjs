// Exercise the committed UI project on an independent, disposable copy.
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { chromium } from 'playwright'
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { join } from 'node:path'
import { start, localPage } from './launch.mjs'

const [root, output, slowCapture] = process.argv.slice(2)
if (!root || !output || existsSync(output) || !existsSync(join(root, 'project.sqlite')))
  throw Error('Supply a disposable copy of example A and a new output file')
const host = await start([root])
let browser
try {
  browser = await chromium.launch({
    headless: false,
    chromiumSandbox: true,
    args: ['--use-angle=swiftshader'],
  })
  const page = await localPage(browser, host, { software: true, viewport: { width: 1536, height: 990 } })
  page.setDefaultTimeout(45000)
  const canvas = page.locator('canvas')
  await page.addInitScript(() => {
    window.stages = []
    new MutationObserver(() => {
      const stage = document.querySelector('footer .taskStrip [role=status]')?.textContent
      if (stage && stage !== window.stages.at(-1)) window.stages.push(stage)
    }).observe(document, { childList: true, subtree: true, characterData: true })
  })
  const button = (name) => page.getByRole('button', { name, exact: true }).first()
  const build = button('Build all · F8')
  const log = {
    browser: browser.version(),
    errors: [],
    rss: [],
    orbit: [],
    tree: [],
    selection: [],
    packets: 0,
    builds: 0,
  }
  page.on('pageerror', (e) => log.errors.push(e.message))
  page.on('request', (r) => {
    if (r.url().endsWith('/v1/command')) {
      const op = r.postDataJSON().op
      if (op === 'scene') log.packets++
      if (op === 'construct') log.builds++
    }
  })
  const cdp = await browser.newBrowserCDPSession()
  async function memory(label) {
    const { processInfo } = await cdp.send('SystemInfo.getProcessInfo')
    const kib = {}
    for (const { id, type } of processInfo) {
      try {
        const size = Number(readFileSync('/proc/' + id + '/status', 'utf8').match(/VmRSS:\s+(\d+)/)[1])
        kib[type] = (kib[type] || 0) + size
      } catch {
        /* short-lived process */
      }
    }
    log.rss.push({ label, kib, heap: Number(await canvas.getAttribute('data-heap')) })
  }
  await page.goto(host.origin)
  await build.click()
  await page.locator('.caption').waitFor({ timeout: 100000 })
  await page
    .getByText(/43 boundaries ·/)
    .first()
    .waitFor()
  await memory('loaded')
  await page.evaluate(() => {
    window.probeCanvas = document.querySelector('canvas')
  })
  for (let i = 0; i < 8; i++) {
    const t = performance.now()
    await page.locator(i % 2 ? '[data-tag="ext1"]' : '[data-tag="r1"]').click()
    await page.locator(i % 2 ? '#cad-dist' : '#cad-w').waitFor()
    log.tree.push(performance.now() - t)
  }
  const field = page.locator('#cad-dist')
  const delay =
    slowCapture &&
    promisify(execFile)('python3', ['-m', 'experiments.p3b1.pause_worker', String(host.child.pid)]).catch(
      (e) => e,
    )
  const startBuild = performance.now()
  await build.click()
  await button('Cancel build').waitFor()
  await field.fill('wbb/2')
  assert.equal(await field.inputValue(), 'wbb/2')
  log.draftMs = performance.now() - startBuild
  log.duringBuild = await button('Cancel build').isVisible()
  if (slowCapture) {
    assert.ok(log.duringBuild)
    await page.locator('footer .taskStrip').click()
    await page.waitForTimeout(1600)
    await page.screenshot({ path: join(slowCapture, 'slow.png') })
    assert.ok(await button('Cancel build').isVisible())
    const result = await delay
    if (result instanceof Error) throw result
    log.simulatedWorkerPauseSeconds = 7
  }
  await build.waitFor()
  assert.equal(await field.inputValue(), 'wbb/2')
  await button('Reset').click()
  await button('Selection').click()
  for (let i = 0; i < 12; i++) {
    const before = await canvas.getAttribute('data-draws')
    const t = performance.now()
    await canvas.press(i % 2 ? 'ArrowLeft' : 'ArrowRight')
    await page.waitForFunction((n) => document.querySelector('canvas').dataset.draws !== n, before)
    log.orbit.push({
      ms: performance.now() - t,
      worker: Number(await canvas.getAttribute('data-render-ms')),
    })
  }
  const camera = await canvas.getAttribute('data-camera')
  for (let i = 0; i < 12; i++) {
    const t = performance.now()
    await page
      .locator('.cadChips button')
      .nth(Math.floor(i / 2))
      .click()
    await page.locator('canvas[data-highlights="' + (1 - (i % 2)) + '"]').waitFor()
    log.selection.push(performance.now() - t)
  }
  assert.equal(await canvas.getAttribute('data-camera'), camera)
  await memory('after 12 camera and 12 selection updates')
  assert.equal(log.builds, 2)
  assert.equal(log.packets, 1)
  await build.click()
  await button('Cancel build').click()
  await page.getByRole('alert').filter({ hasText: 'cancelled' }).waitFor()
  await page.locator('.caption').waitFor()
  assert.equal(await page.evaluate(() => window.probeCanvas === document.querySelector('canvas')), true)
  assert.equal(log.packets, 1)
  assert.equal(log.builds, 3)
  assert.deepEqual(log.errors, [])
  await memory('cancelled')
  log.activities = await page.evaluate(() => window.stages)
  await cdp.detach()
  writeFileSync(output, JSON.stringify(log, null, 2) + '\n', { flag: 'wx' })
} finally {
  await browser?.close()
  host.close()
}
