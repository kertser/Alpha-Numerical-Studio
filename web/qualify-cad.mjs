import { chromium } from 'playwright'
import { mkdirSync, existsSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { start, localPage } from './launch.mjs'
import { tunnel } from './remote.mjs'
const [root, out, profile = 'busbar', asset, server, checkout] = process.argv.slice(2)
const history = profile === 'history' && asset === 'resume-disposable-replay'
if (!root || !out || (existsSync(root) && !server && !history))
  throw Error('Provide new disposable project and output directory')
mkdirSync(out, { recursive: true })
const science = ['coupled', 'heat'].includes(profile)
const scale = Number(process.env.STUDIO_SCALE || 1)
const host = server ? await tunnel(server, checkout, root) : await start([root, '--cad'])
let browser, page
const log = {
  profile,
  forwarded: !!server,
  edits: [],
  builds: [],
  tree: [],
  selections: [],
  transfer: [],
  frames: [],
  errors: [],
}
try {
  browser = await chromium.launch({
    headless: process.env.STUDIO_HEADLESS === '1',
    chromiumSandbox: true,
    ...(process.env.STUDIO_SYSTEM_CHROME ? { channel: 'chrome' } : {}),
    args: ['--use-angle=swiftshader'],
  })
  log.browser = browser.version()
  page = await localPage(browser, host, {
    software: true,
    deviceScaleFactor: scale,
    viewport: { width: scale === 1 ? 1536 : 1280, height: 990 },
  })
  page.setDefaultTimeout(25000)
  page.on('pageerror', (e) => log.errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error') console.warn(m.text().slice(0, 250))
  })
  page.on('response', async (r) => {
    if (r.status() >= 400) {
      console.warn(r.status(), new URL(r.url()).pathname, r.request().postDataJSON()?.op)
    }
    if (r.headers()['content-type'] === 'application/octet-stream') {
      await r.finished()
      const t = r.request().timing()
      log.transfer.push({
        bytes: (await r.request().sizes()).responseBodySize,
        ms: t.responseEnd - t.requestStart,
      })
    }
  })
  const button = (name) => page.getByRole('button', { name, exact: true }).first()
  const click = async (name) => button(name).click()
  const field = (k) => page.locator('#cad-' + k)
  const shot = (name) =>
    process.env.STUDIO_WORKFLOW && !['functions', 'physics', 'mesh', 'monitor', 'cut'].includes(name)
      ? undefined
      : page.screenshot({ path: join(out, name + '.png'), timeout: 120000 })
  let revision = 1
  async function edit(name) {
    const t = performance.now()
    await click(name)
    await page
      .locator('footer')
      .getByText('r' + ++revision + ' saved', { exact: false })
      .waitFor()
    log.edits.push(performance.now() - t)
  }
  async function tree(tag) {
    const t = performance.now()
    await page.locator('[data-tag="' + tag + '"]').click()
    if (tag === 'geom1' || tag.startsWith('wp')) await page.locator('.cadPalette').waitFor()
    log.tree.push(performance.now() - t)
  }
  async function insert(parent, kind, fields = {}, sets = []) {
    console.log('add', kind)
    await tree(parent)
    await page.locator('[data-kind="geom.' + kind + '"]').click()
    for (const [k, v] of Object.entries(fields)) {
      if (k === 'file') {
        await field(k).setInputFiles(v)
        await page
          .locator('.cadField small')
          .filter({ hasText: /[0-9a-f]{64}/ })
          .waitFor()
      } else if (['plane', 'ptype', 'base'].includes(k)) await field(k).selectOption(v)
      else await field(k).fill(v)
    }
    for (const [i, tag] of sets)
      await page
        .locator('.cadObjects')
        .nth(i)
        .locator('label')
        .filter({ hasText: '· ' + tag })
        .click()
    await edit('Add feature')
  }
  async function build(all = false) {
    const t = performance.now()
    await click(all ? 'Build all · F8' : 'Build selected · F7')
    if (profile === 'import' && !log.builds.length) {
      await page.locator('footer .taskStrip').waitFor()
      await shot('import-progress')
    }
    await page
      .locator('footer')
      .getByText('Viewing r' + revision, { exact: true })
      .waitFor({ timeout: 50000 })
    const native = performance.now() - t
    await page
      .locator('.caption')
      .filter({ hasText: 'r' + revision + ' ' })
      .waitFor({ timeout: 100000 })
    log.builds.push({ nativeRoundTrip: native, display: performance.now() - t })
  }
  const params = async (text) => {
    await tree('param')
    await click('Text entry')
    await page
      .getByRole('textbox', { name: 'Parameters', exact: true })
      .filter({ visible: true })
      .first()
      .fill(text)
    await click('Use in table')
    await edit('Apply parameters')
  }
  await page.goto(host.origin)
  if (server) await page.getByText(/Remote · SSH/).waitFor()
  if (history) {
    const prior = JSON.parse(readFileSync(join(out, 'coupled.json'), 'utf8'))
    assert.equal(prior.profile, 'coupled')
    assert.equal(prior.revision, 28)
    revision = prior.revision
    const { qualifyHistory } = await import('./qualify-science.mjs')
    await qualifyHistory({ page, tree, params, build, edit, shot, click, log })
  } else {
    await edit('3D component')
    if (profile === 'busbar' || profile === 'coupled') {
      await params(
        'L = 9[cm]\nrad_1 = 6[mm]\ntbb = 5[mm]\nwbb = 5[cm]\nmh = 3[mm]\nhtc = 5[W/(m^2*K)]\nVtot = 20[mV]',
      )
      await insert('geom1', 'workplane', { plane: 'xz' })
      await insert('wp1', 'rectangle', { w: 'L+2*tbb', h: '0.1' })
      await insert('wp1', 'rectangle', { w: 'L+tbb', h: '0.1-tbb', y: 'tbb' })
      await insert('wp1', 'difference', {}, [
        [0, 'r1'],
        [1, 'r2'],
      ])
      await build()
      await insert('wp1', 'fillet2d', { points: '3', r: 'tbb' })
      await build()
      await insert('wp1', 'fillet2d', { points: '6', r: '2*tbb' })
      await build()
      await shot('sketch')
      await insert('geom1', 'extrude', { dist: 'wbb' }, [[0, 'wp1']])
      await build()
      await insert('geom1', 'workplane', { ptype: 'face', face: '8' })
      await insert('wp2', 'circle', { r: 'rad_1' })
      await insert('geom1', 'extrude', { dist: '-2*tbb' }, [[0, 'wp2']])
      await build()
      await insert('geom1', 'workplane', { ptype: 'face', face: '4' })
      await insert('wp3', 'circle', { x: '-L/2+1.5[cm]', y: '-wbb/4', r: 'rad_1' })
      await insert('wp3', 'copy', { dy: 'wbb/2' }, [[0, 'c2']])
      await insert('geom1', 'extrude', { dist: '-2*tbb' }, [[0, 'wp3']])
    } else if (profile === 'heat') {
      await params('length = 100[mm]')
      await insert('geom1', 'block', { w: 'length', d: '20[mm]', h: '10[mm]' })
    } else if (profile === 'import') {
      await tree('geom1')
      await field('unit').selectOption('mm')
      await edit('Apply changes')
      await insert('geom1', 'import', { file: asset })
      const original = page.waitForEvent('download')
      await click('Download original')
      const file = await original
      assert.deepEqual(readFileSync(await file.path()), readFileSync(asset))
      log.originalBytes = readFileSync(asset).length
      await insert('geom1', 'move', { dx: '2[mm]' }, [[0, 'imp1']])
    } else {
      await params('width = 2[m]')
      await insert('geom1', 'block', { w: 'width' })
      await insert('geom1', 'cylinder', { x: 'width/2', y: '0.5', r: '0.2', h: '3', z: '-1' })
      await insert('geom1', 'difference', {}, [
        [0, 'blk1'],
        [1, 'cyl1'],
      ])
      await insert('geom1', 'move', { dx: '5' }, [[0, 'dif1']])
    }
    await build(true)
    if (profile === 'busbar') {
      await page.locator('.mainCommands').getByText('View', { exact: true }).click()
      await page.locator('.commandMenu [data-command=measure]').click()
      await page
        .getByText(/43 boundaries ·/)
        .first()
        .waitFor()
    }
    await shot(profile)
    if (science) {
      const { qualifyScience } = await import('./qualify-science.mjs')
      log.scale = scale
      await qualifyScience({ page, profile, edit, shot, click, log, out })
    } else {
      await page.locator('.menu [data-command=selection]').click()
      const canvas = page.locator('canvas')
      await page.getByLabel('Click depth').selectOption('through')
      if (profile === 'independent') {
        const box = await canvas.boundingBox()
        const before = log.transfer.length
        for (const dx of [0, -0.1, 0.1, -0.15, 0.15]) {
          await page.mouse.move(box.x + box.width * (0.5 + dx), box.y + box.height / 2)
          await page.waitForTimeout(400)
          if (await page.locator('.cadHint').count()) break
        }
        const hover = page.locator('.cadHint')
        await hover.waitFor({ timeout: 3500 })
        log.hover = await hover.innerText()
        await page.mouse.down()
        await page.mouse.up()
        await page.getByText(/Provisional selection · 1 \/ /).waitFor()
        await canvas.press('n')
        await click('Clear')
        assert.equal(log.transfer.length, before)
      }
      if (profile === 'busbar') {
        await page.getByLabel('Entity IDs').fill('7,14,43')
        await click('Select IDs')
        await page.getByText('Provisional selection · 3 / 43').waitFor()
        await page.locator('canvas[data-highlights="3"]').waitFor()
        await shot('contacts')
      }
      for (let i = 0; i < 6; i++) {
        const draws = await canvas.getAttribute('data-draws')
        const t = performance.now()
        await page.locator('.cadChips button').nth(i).click()
        const selected = await page.locator('.cadChips button[aria-pressed="true"]').count()
        await page.waitForFunction(
          ([d, n]) => {
            const data = document.querySelector('canvas').dataset
            return data.draws !== d && +data.highlights === n
          },
          [draws, selected],
        )
        log.selections.push(performance.now() - t)
        log.frames.push(Number(await canvas.getAttribute('data-render-ms')))
      }
      log.heapBytes = Number(await canvas.getAttribute('data-heap'))
      await page.getByLabel('Entity level').selectOption('point')
      await page.locator('.cadChips button').first().click()
      await page.getByLabel('Entity level').selectOption('edge')
      await page.locator('.cadChips button').first().click()
      await page.getByLabel('Entity level').selectOption('domain')
      await page.locator('.cadChips button').first().click()
      const bodies = await page.locator('.cadChips button').count()
      await canvas.press('Control+a')
      await page.getByText('Provisional selection · ' + bodies + ' / ' + bodies).waitFor()
      await canvas.press('Control+i')
      await page.getByText('Provisional selection · 0 / ' + bodies).waitFor()
      await page.locator('.cadChips button').first().click()
      // A single domain already occupies the whole scene.
      await click(profile === 'independent' ? 'Hide' : 'Isolate')
      await click('Show all')
      await page.locator('.cadChips button').first().click()
      await page.getByLabel('Selection name').fill('Body')
      await edit('Save set')
      await build(true)
      await page.locator('.menu [data-command=selection]').click()
      await page.getByText(/1 → 1 unchanged/).waitFor()
      if (profile === 'independent') {
        await page.getByLabel('Entity level').selectOption('point')
        await page.locator('.cadChips button').first().click()
        await tree('geom1')
        await page.locator('[data-kind="geom.block"]').click()
        await page.getByRole('button', { name: /Place at vertex 1/ }).click()
        log.vertex = await Promise.all(['x', 'y', 'z'].map((k) => field(k).inputValue()))
        assert.deepEqual(log.vertex.map(Number), [5, 0, 0])
      }
    }
  }
  assert.equal(log.errors.length, 0)
  log.revision = revision
  writeFileSync(join(out, profile + '.json'), JSON.stringify(log, null, 2) + '\n')
} catch (e) {
  if (page) {
    console.log((await page.locator('body').innerText()).slice(0, 1500))
    await page.screenshot({ path: join(out, 'failed-' + profile + '.png') })
  }
  throw e
} finally {
  await browser?.close()
  host.close()
}
