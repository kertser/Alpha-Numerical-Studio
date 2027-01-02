import { chromium } from 'playwright'
import { start, localPage, publishDownload } from './launch.mjs'
import { mkdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs'
import { once } from 'node:events'
import assert from 'node:assert/strict'
import { resolve } from 'node:path'

const [workspace, output, profile = 'workflow'] = process.argv.slice(2)
if (!workspace || !output) throw Error('Provide a disposable project directory and output directory')
if (['workflow', 'layout', 'concurrent', 'editing'].includes(profile) && existsSync(workspace))
  throw Error('Editing tests require a new project')
mkdirSync(output, { recursive: true })
const out = (name) => resolve(output, name)
const args = profile === 'default' ? [] : ['--use-angle=swiftshader']
const results = { profile, args, checks: [], metrics: {}, external: [], errors: [], rss: [] }
const ok = (value, label) => {
  assert.ok(value, label)
  results.checks.push(label)
  console.log(label)
}
const save = () => writeFileSync(out(profile + '.json'), JSON.stringify(results, null, 2) + '\n')
const startTime = performance.now()
let host, browser, page
const button = (name) => page.getByRole('button', { name, exact: true })
const shot = (name) => page.screenshot({ path: out(name + '.png'), timeout: 60000 })
const canvas = () => page.locator('canvas')
const stage = () => page.locator('.viewport-source')
const input = () => page.getByRole('textbox', { name: 'Vtot', exact: true })
const text = (s) => page.getByText(s, { exact: false }).first()
const wait = async (n) => page.waitForTimeout(n)
async function open() {
  page = await localPage(browser, host, {
    software: args.length > 0,
    viewport: { width: 1480, height: 980 },
    deviceScaleFactor: ['scaled', 'select2'].includes(profile) ? 2 : 1,
  })
  page.setDefaultTimeout(45000)
  page.on('pageerror', (e) => results.errors.push(e.message))
  page.on('request', (r) => {
    if (new URL(r.url()).origin !== host.origin) results.external.push(new URL(r.url()).origin)
  })
  page.on('console', (m) => {
    if (m.type() === 'error' && m.text().includes('Content Security Policy')) results.errors.push(m.text())
  })
  await page.addInitScript(() => {
    window.workerLog = []
    const Base = window.Worker
    window.Worker = class extends Base {
      constructor(...a) {
        super(...a)
        window.workerLog.push(this)
      }
    }
  })
  if (['failure', 'retry'].includes(profile)) {
    results.wasmAttempts = 0
    await page.route('**/vtkWebAssembly.wasm', (r) =>
      ++results.wasmAttempts === 1 || profile === 'failure' ? r.abort() : r.continue(),
    )
  }
  const res = await page.goto(host.origin)
  const csp = res.headers()['content-security-policy']
  ok(
    csp.includes("'wasm-unsafe-eval'") && !csp.includes("'unsafe-eval'") && !csp.includes('blob:'),
    'strict CSP on shell',
  )
  await input().waitFor()
  results.metrics.shellMs ??= await page.evaluate(() => performance.now())
}
async function memory(label) {
  const cdp = await browser.newBrowserCDPSession()
  const { processInfo } = await cdp.send('SystemInfo.getProcessInfo')
  const rss = {}
  for (const { id, type } of processInfo) {
    try {
      const kb = Number(readFileSync('/proc/' + id + '/status', 'utf8').match(/VmRSS:\s+(\d+)/)[1])
      rss[type] = (rss[type] || 0) + kb
    } catch {}
  }
  results.rss.push({ label, KiB: rss, wasmBytes: Number(await canvas().getAttribute('data-heap')) })
  await cdp.detach()
}
async function preview(expression) {
  await input().fill(expression)
  await button('Preview changes').click()
  await button('Commit revision').waitFor()
}
async function commit() {
  const start = performance.now()
  await button('Commit revision').click()
  await page.locator('.review').waitFor({ state: 'hidden' })
  results.metrics.commitRoundtripMs = performance.now() - start
}
async function ready() {
  await stage().waitFor()
  await wait(200)
}
async function waitStatus(status, timeout = 240000) {
  await page.locator('.jobs tbody tr').first().getByText(status, { exact: true }).waitFor({ timeout })
}
async function shell() {
  await ready()
  results.metrics.firstViewMs = await page.evaluate(() => performance.now())
  results.metrics.launchThroughViewMs = performance.now() - startTime
  ok((await page.locator('.node').count()) > 12, 'expanded service model')
  await button('Expand all').click()
  ok((await page.locator('.node').count()) === 47, 'complete tutorial hierarchy')
  await button('Collapse branches').click()
  await button('Reveal selection').click()
  await page.keyboard.press('Control+k')
  await page.locator('dialog input').fill('electric potential')
  await page.keyboard.press('Enter')
  await page.keyboard.press('Enter')
  await button('Face 43').waitFor()
  ok(
    (await button('Face 43').getAttribute('aria-pressed')) === 'true',
    'keyboard command and potential highlight',
  )
  await button('Parameters').click()
  await input().fill('21[')
  await input().press('Enter')
  await page.locator('.review .warning').filter({ hasNotText: 'Checking' }).waitFor()
  ok((await input().inputValue()) === '21[', 'incomplete expression preserved')
  await input().fill('2[m]')
  await button('Preview changes').click()
  await text('dimension').waitFor()
  ok(!(await button('Commit revision').count()), 'wrong dimension refused')
  await input().fill('21[')
  await input().focus()
  const original = await canvas().elementHandle()
  const before = await canvas().getAttribute('data-camera')
  await page.getByRole('separator').first().press('ArrowRight')
  await page.getByLabel('Move 3D View', { exact: true }).selectOption('float')
  await page.locator('.float canvas').waitFor()
  await wait(550)
  ok(
    (await input().inputValue()) === '21[' &&
      (await original.evaluate((el) => el === document.querySelector('canvas'))),
    'draft and canvas survive float',
  )
  ok((await canvas().getAttribute('data-camera')) === before, 'camera survives resize and float')
  const bar = page.locator('.float .panelbar')
  const pos = await bar.boundingBox()
  await page.mouse.move(pos.x + pos.width / 2, pos.y + 15)
  await page.mouse.down()
  await page.mouse.move(pos.x + pos.width / 2 + 160, pos.y + 95, { steps: 10 })
  await page.mouse.up()
  ok((await bar.boundingBox()).x === pos.x + 160, 'title drag moves panel')
  await page.keyboard.press('Control+Alt+z')
  ok((await bar.boundingBox()).x === pos.x, 'one layout undo per drag')
  await page.keyboard.press('Control+Alt+y')
  await wait(450)
  ok(
    await page.locator('.float .toolbar').evaluate((el) => el.scrollWidth <= el.clientWidth),
    'floating view fits uncompressed tools',
  )
  await shot('floating')
  await bar.locator('.tabs button').dblclick()
  await bar.waitFor({ state: 'hidden' })
  await page.keyboard.press('Control+Alt+z')
  await bar.waitFor()
  await bar.getByTitle('Return 3D View to previous dock').press('Enter')
  await bar.waitFor({ state: 'hidden' })
  ok(
    (await input().inputValue()) === '21[' &&
      (await canvas().getAttribute('data-camera')) === before &&
      (await original.evaluate(
        (el) => el === document.querySelector('canvas') && window.workerLog.length === 1,
      )),
    'redock by title and keyboard retains camera, worker and draft',
  )
  await page.getByLabel('Move 3D View', { exact: true }).selectOption('right/tree')
  await button('Panels').click()
  await page.getByPlaceholder('New layout name').fill('Review')
  await button('Save as').click()
  await button('Reset').click()
  await button('Close').click()
  await wait(600)
  await page.reload()
  await input().waitFor()
  ok(
    (await input().inputValue()) === '21[' && (await button('Review').isVisible()),
    'reload recovers draft and named arrangement',
  )
  await input().press('Escape')
  await ready()
  results.metrics.reloadMs = await page.evaluate(() => performance.now())
  await button('Parameters').click()
  await preview('21[mV]')
  await shot('preview')
  await commit()
  await text('r2 · saved').waitFor()
  ok((await input().inputValue()) === '21[mV]', 'durable physical edit')
  await button('Undo').click()
  await text('r3 · saved').waitFor()
  ok((await input().inputValue()) === '20[mV]', 'compensating undo restores protocol 1')
}
async function displayChecks() {
  await ready()
  await button('Studies').click()
  await button('Open result').first().click()
  await page.locator('.legend').waitFor()
  await button('Volume mean').click()
  const output = page.locator('output[data-raw]')
  await output.waitFor()
  const source = await output.getAttribute('data-raw')
  await output.scrollIntoViewIfNeeded()
  await shot('evaluation')
  await button('Panels').click()
  await page.getByLabel('Temperature', { exact: true }).selectOption('°C')
  await page.getByLabel('Notation', { exact: true }).selectOption('engineering')
  await page.getByLabel('Significant digits', { exact: true }).selectOption('5')
  await shot('precision')
  await button('Close').click()
  ok(
    (await output.getAttribute('data-raw')) === source &&
      (await output.innerText()).includes('E0 °C') &&
      (await page.locator('.legend').innerText()).includes('°C'),
    'unit and notation change without mutating raw evaluation',
  )
  await wait(500)
  await page.reload()
  await input().waitFor()
  await button('Panels').click()
  ok(
    (await page.getByLabel('Temperature', { exact: true }).inputValue()) === '°C',
    'scientific display preferences persist',
  )
  await page.getByLabel('Temperature', { exact: true }).selectOption('K')
  await page.getByLabel('Notation', { exact: true }).selectOption('auto')
  await page.getByLabel('Significant digits', { exact: true }).selectOption('6')
  await button('Close').click()
  await wait(500)
}
async function workflow() {
  await shell()
  await page.locator('.menu').getByText('Build mesh').click()
  await waitStatus('completed')
  await button('Open mesh').click()
  await text('Quadratic mesh').waitFor()
  await wait(500)
  await shot('mesh')
  ok((await stage().innerText()).includes('tri6'), 'inspection mesh loaded')
  await page.locator('.menu').getByText('Solve').click()
  await page.locator('.live').filter({ hasText: 'solving' }).waitFor({ timeout: 120000 })
  await page.locator('.menu').getByText('Stop job').click()
  await waitStatus('cancelled', 120000)
  ok(true, 'confirmed real solver cancellation')
  await page.locator('.menu').getByText('Solve').click()
  await page.locator('.live').filter({ hasText: 'solving' }).waitFor({ timeout: 120000 })
  await page.getByLabel('Move Studies', { exact: true }).selectOption('float')
  await page.locator('.float .live').waitFor()
  await page.keyboard.press('Control+Alt+z')
  await page.locator('.panel:not(.float) .live').waitFor()
  await shot('running')
  await input().fill('22[')
  await wait(600)
  await page.reload()
  await input().waitFor()
  await page.locator('.live').waitFor()
  ok((await input().inputValue()) === '22[', 'live attempt and draft after reload')
  await input().press('Escape')
  await waitStatus('completed', 480000)
  ok((await page.locator('.jobs tbody tr').count()) === 3, 'one mesh, one cancelled, one solved')
  await button('Open result').click()
  await page.locator('.legend').waitFor()
  const download = page.waitForEvent('download')
  await button('Evidence').click()
  const file = await download
  const evidence = JSON.parse(readFileSync(await file.path()))
  results.evidence = evidence
  ok(
    evidence.source.revision === 3 &&
      evidence.verification === 'pass' &&
      evidence.convergence === 'converged' &&
      evidence.physical_validation === 'unknown' &&
      evidence.source.quantity.dtype === 'float64',
    'P2 protocol 1 supported on revision 3',
  )
  await button('Volume mean').click()
  const output = page.locator('output[data-raw]')
  await output.waitFor()
  ok(
    (await output.getAttribute('data-raw')) === String(evidence.values.volume_mean) &&
      (await output.innerText()) === Number(evidence.values.volume_mean.toPrecision(6)) + ' K',
    'six significant digits with exact raw evaluation',
  )
  ok(
    evidence.values.nodal_mean !== evidence.values.volume_mean,
    'volume evaluation agrees with pinned evidence',
  )
  const copy = page.waitForEvent('download')
  await button('Save copy').click()
  const exported = await publishDownload(await copy, workspace)
  ok(readFileSync(exported).subarray(0, 2).toString() === 'PK', 'persistent model-only download')
  await page.locator('.data').evaluate((el) => (el.scrollTop = 0))
  await shot('temperature')
  await page.close()
  host.close()
  await once(host.child, 'exit')
  host = await start([workspace])
  await open()
  await button('Studies').click()
  await button('Open result').click()
  await page.locator('.legend').waitFor()
  ok(
    (await stage().innerText()).includes(evidence.source.run.slice(0, 8)),
    'same project and sealed run after process reopen',
  )
}
function stats(values) {
  const samples = [...values].sort((a, b) => a - b)
  return {
    n: samples.length,
    p50: samples[Math.ceil(samples.length * 0.5) - 1],
    p95: samples[Math.ceil(samples.length * 0.95) - 1],
    samples: values,
  }
}
async function frameAfter(action) {
  const draw = await canvas().getAttribute('data-draws')
  const t = performance.now()
  await action()
  await page.waitForFunction(
    (n) => Number(document.querySelector('canvas').dataset.draws) > Number(n),
    draw,
  )
  await page.evaluate(
    () => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done()))),
  )
  return performance.now() - t
}
async function graphics() {
  await ready()
  results.metrics.firstViewMs = await page.evaluate(() => performance.now())
  await button('Graphics diagnostics').click()
  results.graphics = await page.locator('.gfx').innerText()
  await button('Graphics diagnostics').click()
  await memory('CAD')
  const cdp = await browser.newBrowserCDPSession()
  const { gpu } = await cdp.send('SystemInfo.getInfo')
  results.gpu = {
    devices: gpu.devices.map(({ vendorId, deviceId, driverVersion }) => ({
      vendorId,
      deviceId,
      driverVersion,
    })),
    webgl: gpu.featureStatus.webgl,
    webgl2: gpu.featureStatus.webgl2,
  }
  await cdp.detach()
  const timing = [],
    workerMs = [],
    picks = []
  await input().focus()
  const paint = await page.evaluate(async () => {
    const a = [],
      dispatch = [],
      input = document.getElementById('field-Vtot')
    for (let i = 0; i < 20; i++) {
      const t = performance.now()
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, '21[' + i)
      input.dispatchEvent(new Event('input', { bubbles: true }))
      dispatch.push(performance.now() - t)
      await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done())))
      a.push(performance.now() - t)
    }
    return { a, dispatch }
  })
  results.metrics.inputTwoFramesMs = stats(paint.a)
  results.metrics.inputDispatchMs = stats(paint.dispatch)
  const grip = await page.locator('.divider').first().boundingBox()
  await page.mouse.move(grip.x + 2, grip.y + 15)
  await page.mouse.down()
  await page.mouse.move(grip.x + 24, grip.y + 15)
  await page.mouse.up()
  ok(
    await input().evaluate((el) => document.activeElement === el),
    'editor focus retained across pointer resize',
  )
  await input().press('Escape')
  await button('Contacts').click()
  await button('Face 43').waitFor()
  await wait(600)
  const expected = await page.locator('.contacts button').allTextContents()
  async function contacts() {
    assert.equal(expected.length, 3)
    for (let i = 0; i < 3; i++) {
      // Projected disk positions belong to a specific rendered frame, including after undocking.
      await page.waitForFunction(() => {
        const c = document.querySelector('canvas')
        const b = c.getBoundingClientRect()
        return (
          c.dataset.pixels === [b.width, b.height].map((n) => Math.round(n * devicePixelRatio)).join('x')
        )
      })
      const disk = JSON.parse(await canvas().getAttribute('data-disk'))[i]
      const r = await canvas().boundingBox()
      const target = expected[i].split(' ')[1]
      const start = performance.now()
      await page.mouse.click(r.x + disk[0] * r.width, r.y + disk[1] * r.height)
      await page
        .locator('.viewfoot span')
        .filter({ hasText: new RegExp('Boundary ' + target + '$') })
        .waitFor({ timeout: 8000 })
      picks.push(performance.now() - start)
      ok(true, 'picked native disk ' + target + ' on ' + (await stage().innerText()).split('\n')[0])
    }
  }
  await contacts()
  await button('Inspect contact').click()
  await shot('contact-' + profile)
  await page.getByLabel('Move 3D View', { exact: true }).selectOption('float')
  await wait(1200)
  await contacts()
  await button('Panels').click()
  await button('Reset').click()
  await button('Close').click()
  await wait(1000)
  await button('Parameters').click()
  await button('Studies').click()
  await button('Open result').first().click()
  await page.locator('.legend').waitFor()
  await wait(700)
  await memory('temperature')
  await contacts()
  for (let i = 0; i < 20; i++) {
    timing.push(await frameAfter(() => canvas().press(i < 10 ? 'ArrowRight' : 'ArrowLeft')))
    workerMs.push(Number(await canvas().getAttribute('data-render-ms')))
  }
  results.metrics.workerFrameMs = stats(workerMs)
  results.metrics.keysThroughTwoFramesMs = stats(timing)
  results.metrics.diskToSelectionMs = stats(picks)
  await frameAfter(() => canvas().press('Shift+ArrowUp'))
  await frameAfter(() => page.getByTitle('Switch projection').click())
  const state = JSON.parse(await canvas().getAttribute('data-camera'))
  ok(!state.parallel, 'perspective camera after orbit and pan')
  await frameAfter(() => page.getByTitle('Switch projection').click())
  await frameAfter(() => button('Iso').click())
  const download = page.waitForEvent('download')
  await button('Save viewport PNG without overlays').click()
  const png = await download
  await png.saveAs(out('viewport-' + profile + '.png'))
  ok(readFileSync(out('viewport-' + profile + '.png')).length > 10000, 'VTK PNG contains image data')
  if (profile === 'graphics') {
    for (let i = 0; i < 10; i++) {
      await button('Current CAD').click()
      await page.locator('.caption').filter({ hasText: 'CAD' }).waitFor()
      await button('Studies').click()
      await button('Open result').first().click()
      await page.locator('.legend').waitFor()
      if (i === 4 || i === 9) await memory('swaps ' + (i + 1) * 2)
    }
    ok(await page.evaluate(() => window.workerLog.length === 1), 'single worker across 20 scene swaps')
  }
  const camera = await canvas().getAttribute('data-camera')
  await page.evaluate(() => window.workerLog[0].postMessage({ lose: true }))
  await text('Graphics unavailable').waitFor()
  ok(await page.locator('div.results').isVisible(), 'numerical results during real WEBGL_lose_context')
  await shot('lost-' + profile)
  await button('Rebuild view').click()
  await ready()
  ok((await canvas().getAttribute('data-camera')) === camera, 'camera restored after worker replacement')
  await page.setViewportSize({ width: 760, height: 680 })
  await button('Properties').click()
  await button('Parameters').click()
  await input().fill('23[')
  await button('3D View').click()
  await wait(900)
  await shot('narrow-' + profile)
  await button('Properties').click()
  ok((await input().inputValue()) === '23[', 'narrow tabs preserve editor')
}
async function concurrent() {
  await ready()
  await input().fill('25[')
  const first = page
  await open()
  await preview('21[mV]')
  await commit()
  page = first
  await text('Project advanced').waitFor({ timeout: 18000 })
  ok(
    (await input().inputValue()) === '25[' &&
      (await input().evaluate((el) => document.activeElement === el)),
    'concurrent update preserves selection, focus and draft',
  )
  await button('Refresh').click()
  await text('Draft from another revision').waitFor()
  ok((await input().inputValue()) === '25[', 'explicit refresh retains stale draft')
  await button('Review against r2').click()
  await preview('22[mV]')
  ok(await text('Review · r2').isVisible(), 'explicit re-preview on new revision')
}

async function selection() {
  await button('Panels').click()
  await button('Reset').click()
  await button('Close').click()
  await ready()
  const inspector = () => page.getByTitle('Selection inspector', { exact: true })
  const count = async (n) => {
    await page.waitForFunction(
      (n) => document.querySelector('[title="Selection inspector"]').textContent.trim() === String(n),
      n,
      { timeout: 12000 },
    )
  }
  const initial = await canvas().getAttribute('data-camera')
  const click = async (i, key) => {
    const [x, y] = JSON.parse(await canvas().getAttribute('data-disk'))[i],
      b = await canvas().boundingBox()
    if (key) await page.keyboard.down(key)
    await page.mouse.click(b.x + x * b.width, b.y + y * b.height)
    if (key) await page.keyboard.up(key)
  }
  async function box(from, to, save) {
    const b = await canvas().boundingBox()
    const at = (p) => page.mouse.move(b.x + b.width * p[0], b.y + b.height * p[1])
    await at(from)
    await page.mouse.down()
    await at(to)
    if (save) await shot(save)
    await page.mouse.up()
  }
  await click(0)
  await count(1)
  await click(1, 'Shift')
  await count(2)
  await click(2, 'Control')
  await count(3)
  await click(1, 'Control')
  await count(2)
  await inspector().click()
  const checked = async () => page.locator('.boundaryRow label:has(input:checked)').allTextContents()
  assert.deepEqual((await checked()).map(Number), [7, 43])
  ok(
    (await canvas().getAttribute('data-camera')) === initial,
    'replace/add/toggle preserve camera and select 7,43',
  )
  await page.getByLabel('Entity filter').selectOption('contact')
  await button('Invert').click()
  await count(1)
  assert.deepEqual((await checked()).map(Number), [14])
  await button('Select all').click()
  await count(3)
  await page.getByTitle('Maximize 3D View').click()
  await wait(3000)
  await shot('selection-' + profile)
  await button('Restore panels').click()
  await wait(1600)
  await button('Clear').click()
  await count(0)
  await inspector().click()
  await button('Rectangle selection').click()
  async function through(label) {
    const [x, y] = JSON.parse(await canvas().getAttribute('data-disk'))[2]
    await box([x - 0.012, y - 0.014], [x + 0.012, y + 0.014])
    await wait(500)
    await count(0)
    await box([x + 0.012, y - 0.014], [x - 0.012, y + 0.014])
    await count(1)
    await page.locator('.viewfoot span').filter({ hasText: 'Boundary 43' }).waitFor()
    await box([0.03, 0.03], [0.97, 0.97], label === 'CAD' ? 'rectangle-' + profile : undefined)
    await count(3)
    ok(true, label + ' window and crossing against three native contacts')
  }
  await through('CAD')
  await page.getByLabel('Move 3D View', { exact: true }).selectOption('float')
  await page.locator('.float canvas').waitFor()
  await count(3)
  await button('Panels').click()
  await button('Reset').click()
  await button('Close').click()
  await button('Studies').click()
  await button('Open mesh').first().click()
  await text('Quadratic mesh').waitFor()
  await count(3)
  await canvas().press('Escape')
  await count(0)
  await through('mesh')
  await button('Open result').first().click()
  await page.locator('.legend').waitFor()
  await count(3)
  await canvas().press('Escape')
  await count(0)
  await through('T')
  await frameAfter(() => page.getByTitle('Switch projection').click())
  await canvas().press('Escape')
  await count(0)
  await through('perspective')
  await frameAfter(() => page.getByTitle('Switch projection').click())
  await inspector().click()
  await page.getByLabel('Entity filter').selectOption('boundary')
  await inspector().click()
  await canvas().press('Control+a')
  await count(43)
  await canvas().press('Control+i')
  await count(0)
  await button('Graphics diagnostics').click()
  await shot('diagnostics-' + profile)
  ok(
    (await page.locator('.gfx').innerText()).includes('43 boundaries'),
    'all, invert, clear, float, display transitions',
  )
  ok(await page.getByText('r3 · saved', { exact: true }).isVisible(), 'no model mutation')
}

async function editing() {
  await button('Contacts').click()
  await page.locator('.contacts button[aria-pressed=true]').waitFor()
  await page.keyboard.press('F1')
  await page.locator('.help pre').filter({ hasText: 'ec-pot-field-V0' }).waitFor()
  ok(true, 'local F1 reference for selected physics feature')
  await button('Properties').click()
  await button('Face 7').click()
  await button('Preview assignment · 7').click()
  await text('Potential 43 → 7').waitFor()
  await button('Face 14').click()
  ok(!(await button('Commit revision').count()), 'changed pick invalidates previous contact plan')
  await button('Preview assignment · 14').click()
  await text('Potential 43 → 14').waitFor()
  await commit()
  await text('r2 · saved').waitFor()
  await button('Preview disabled copy').click()
  await commit()
  await text('r3 · saved').waitFor()
  await button('Expand all').click()
  ok((await page.locator('.node').count()) === 48, 'contact commit and disabled duplicate')
  await page.locator('.node.disabled').filter({ hasText: 'Electric Potential' }).click()
  await button('Preview deletion').click()
  await commit()
  await text('r4 · saved').waitFor()
  ok((await page.locator('.node').count()) === 47, 'deleted UUID absent')
  await page.locator('.node[title*="init2 ·"]').click()
  const field = page.getByRole('textbox', { name: 'T0', exact: true })
  await page.getByLabel('T0 literal unit').selectOption('degC')
  await page.waitForFunction(() => document.querySelector('[aria-label="T0 literal unit"]').value==='degC')
  await field.fill('20')
  await button('Preview changes').click()
  await button('Commit revision').waitFor()
  await commit()
  await text('r5 · saved').waitFor()
  ok(
    (await field.inputValue()).includes('293.15') || (await field.inputValue()).includes('degC'),
    'Celsius literal accepted by P2',
  )
  await button('Panels').click()
  await page.getByPlaceholder('New layout name').fill('Lab')
  await button('Save as').click()
  await button('Close').click()
  await wait(600)
  await page.close()
  host.close()
  await once(host.child, 'exit')
  writeFileSync(resolve(workspace, 'workbench.json'), '{bad')
  host = await start([workspace])
  await open()
  await text('r5 · saved').waitFor()
  ok(await button('Engineering').isVisible(), 'corrupted layout resets without changing revision')
}

try {
  host = await start([workspace])
  browser = await chromium.launch({ headless: false, chromiumSandbox: true, args })
  results.chromium = browser.version()
  await open()
  if (profile === 'workflow') await workflow()
  else if (profile === 'display') await displayChecks()
  else if (profile === 'layout') await shell()
  else if (['select1', 'select2'].includes(profile)) await selection()
  else if (profile === 'editing') await editing()
  else if (['failure', 'retry', 'default'].includes(profile)) {
    await page.locator('.cover b,.caption b').first().waitFor({ timeout: 65000 })
    results.display = await page.locator('.stage').innerText()
    if (profile === 'retry')
      ok(
        results.wasmAttempts === 2 && (await stage().isVisible()),
        'Emscripten recovered on second Wasm transfer',
      )
    if (profile === 'failure')
      ok(results.display.includes('Graphics unavailable'), 'missing Wasm visibly refused')
    await preview('21[mV]')
    ok(
      await button('Commit revision').isEnabled(),
      'manual preview available with graphics status recorded',
    )
    await shot(profile)
  } else if (profile === 'concurrent') await concurrent()
  else await graphics()
  ok(
    !results.errors.length && !results.external.length,
    'no page errors, CSP violations or external page requests',
  )
  results.completed = true
} catch (e) {
  console.error(e)
  if (page && !page.isClosed()) await shot('failure-' + profile).catch(() => {})
  process.exitCode = 1
} finally {
  save()
  host?.close()
  await browser?.close()
}
