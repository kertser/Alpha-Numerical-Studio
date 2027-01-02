// Drive only visible Studio controls. Project native coordinates into the real canvas at each DPI.
import { chromium } from 'playwright'
import { mkdirSync, existsSync, writeFileSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { start, localPage } from './launch.mjs'
import { tunnel } from './remote.mjs'
import { projectPoints } from './src/selection.ts'
const [root, out, scale = '1', server, checkout] = process.argv.slice(2)
if (!root || !out || (!server && existsSync(root)))
  throw Error('Supply a new disposable CAD workspace and output directory')
mkdirSync(out, { recursive: true })
const host = server ? await tunnel(server, checkout, root) : await start([root, '--cad'])
const report = { remote: !!server, checks: [], errors: [], activities: [] }
let page, browser
try {
  browser = await chromium.launch({
    headless: false,
    ...(process.env.STUDIO_SYSTEM_CHROME ? { channel: 'chrome' } : {}),
    chromiumSandbox: true,
    args: ['--use-angle=swiftshader'],
  })
  report.browser = browser.version()
  page = await localPage(browser, host, {
    software: true,
    viewport: { width: +scale === 2 ? 1240 : 1540, height: 950 },
    deviceScaleFactor: +scale,
  })
  page.setDefaultTimeout(22000)
  page.on('pageerror', (e) => report.errors.push(e.message))
  page.on('dialog', async (d) => {
    report.errors.push(d.type())
    await d.dismiss()
  })
  page.on('console', (e) => {
    if (e.text().includes('Content Security Policy')) report.errors.push('CSP violation')
  })
  const check = (pass, label) => {
    assert.ok(pass, label)
    report.checks.push(label)
    console.log(label)
  }
  const button = (name) => page.getByRole('button', { name, exact: true }).first()
  const tag = (name) => page.locator('[data-tag="' + name + '"]')
  const inspectTree = async (id) => {
    await page.locator('.mainCommands').getByRole('button', { name: 'View', exact: true }).click()
    await menu('tree-' + id).click()
  }
  const menu = (id) => page.locator('.commandMenu [data-command="' + id + '"]')
  const shot = (name) => page.screenshot({ path: join(out, name + '.png') })
  let revision = 1
  const saved = async (change = true) => {
    if (change) revision++
    await page
      .locator('footer')
      .filter({ hasText: 'r' + revision + ' saved' })
      .waitFor({ timeout: 30000 })
  }
  const edit = async (name) => {
    await button(name).click()
    await saved()
  }
  const canvas = page.locator('canvas')
  const insert = async (kind, fields = {}, sets = []) => {
    await tag('geom1').click()
    await page.locator('[data-kind="geom.' + kind + '"]').click()
    for (const [k, v] of Object.entries(fields)) await page.locator('#cad-' + k).fill(v)
    for (const [i, t] of sets.entries())
      await page
        .locator('.cadObjects')
        .nth(i)
        .locator('label')
        .filter({ hasText: '· ' + t })
        .click()
    await edit('Add feature')
  }

  const count = (n) =>
    page
      .locator('[title="Selection inspector"]')
      .filter({ hasText: String(n) })
      .waitFor()
  const screen = async (point) => {
    const b = await canvas.boundingBox()
    const [x, y] = projectPoints(
      new Float64Array(point),
      JSON.parse(await canvas.getAttribute('data-camera')),
      b.width / b.height,
    )
    return [b.x + x * b.width, b.y + y * b.height]
  }
  let last
  report.builds = []
  report.transfers = 0
  page.on('response', async (r) => {
    if (!r.ok() || !r.url().endsWith('/v1/command')) return
    const { op } = r.request().postDataJSON()
    if (op === 'scene') report.transfers++
    if (op === 'construct') {
      last = await r.json()
      report.builds.push({
        revision: last.revision,
        build: last.build,
        component: last.component,
        topology: last.topology,
        kernel: last.kernel,
        volumes: last.entities.domain.map((x) => x.measure),
      })
    }
  })
  await page.addInitScript(() => {
    window.workerLog = []
    const Base = Worker
    window.Worker = class extends Base {
      constructor(...a) {
        super(...a)
        window.workerLog.push(this)
      }
    }
  })
  await page.goto(host.origin)
  await saved(false)
  report.dpr = await page.evaluate(() => devicePixelRatio)
  assert.equal(report.dpr, +scale)
  await edit('3D component')
  const built = async () => {
    await page
      .locator('.caption')
      .filter({ hasText: new RegExp('Current model r' + revision + ' ') })
      .waitFor({ timeout: 110000 })
    await page.waitForTimeout(350)
    console.log('shown r' + revision)
  }
  const settle = async () => {
    await page.waitForTimeout(950)
    await page.locator('.cover').waitFor({ state: 'hidden' })
  }
  const showSection = async () => {
    await button('Section view').click()
    await settle()
  }
  const toggleGuide = () => page.getByLabel('Guide', { exact: true }).click()
  const close = () => button('Close view controls').click()
  const eye = page.locator('.treeEye').first()
  async function pixel() {
    const rect = await canvas.boundingBox()
    const png = await page.screenshot({
      clip: {
        x: Math.round(rect.x + rect.width / 2),
        y: Math.round(rect.y + rect.height / 2),
        width: 2,
        height: 2,
      },
    })
    return page.evaluate(
      async (bytes) => {
        const bitmap = await createImageBitmap(new Blob([new Uint8Array(bytes)], { type: 'image/png' }))
        const ctx = new OffscreenCanvas(2, 2).getContext('2d')
        ctx.drawImage(bitmap, 0, 0)
        return Array.from(ctx.getImageData(0, 0, 1, 1).data)
      },
      [...png],
    )
  }
  if (process.env.STUDIO_CASE === 'owner') {
    const baseline = process.env.STUDIO_BASELINE === '1'
    const cylinder = tag('cyl1').locator('..').locator('.treeEye')
    await insert('block')
    await insert('cylinder', { r: '0.32', x: '0.5', y: '0.5', z: '-0.4', h: '1.8' })
    await page.keyboard.press('F8')
    await built()
    await settle()
    const visibleDraw = Number(await canvas.getAttribute('data-draws'))
    assert.ok(visibleDraw > 0, 'Initial geometry rendered')
    await cylinder.click()
    await page.waitForFunction(
      (draw) => Number(document.querySelector('canvas')?.dataset.draws) > draw,
      visibleDraw,
    )
    await settle()
    if (!baseline) await page.locator('canvas[data-curves="12"]').waitFor()
    await shot('hidden')
    const first = last
    if (!baseline) {
      await page.getByLabel('Representation').selectOption('Interfaces')
      await page.locator('canvas[data-curves="15"]').waitFor()
      await shot('interfaces')
      await page.getByLabel('Representation').selectOption('Surface')
      await page.locator('canvas[data-curves="12"]').waitFor()
      check(report.builds.length === 1, 'Interface inspection restores seams without a native build')
      await page.locator('.mainCommands').getByText('View', { exact: true }).click()
      await menu('measure').click()
      const exportFile = page.waitForEvent('download')
      await button('Export CSV').click()
      const csv = readFileSync(await (await exportFile).path(), 'utf8')
      assert.ok(
        csv.includes(first.topology) &&
          csv.includes('volume_m3') &&
          csv.includes(first.entities.domain[0].measure.toString()),
      )
    }
    const camera = await canvas.getAttribute('data-camera')
    assert.match(await cylinder.getAttribute('title'), /^Show /)
    const completed = page.waitForResponse(
      (r) => r.url().endsWith('/v1/command') && r.request().postDataJSON()?.op === 'construct',
    )
    await page.keyboard.press('F8')
    await completed
    await settle()
    await built()
    assert.equal(report.builds.length, 2)
    assert.equal(first.topology, last.topology)
    await shot('rebuilt')
    check(
      (await cylinder.getAttribute('title')).startsWith(baseline ? 'Hide ' : 'Show '),
      baseline ? 'Reproduced visibility reset after F8' : 'Hidden object retained through F8',
    )
    if (!baseline) {
      assert.equal(camera, await canvas.getAttribute('data-camera'))
      await cylinder.click()
    }
    await tag('blk1').click()
    await tag('cyl1').click({ modifiers: ['Control'] })
    await page.locator('.chosenFeatures [data-command="geom.union"]').click()
    await edit('Add feature')
    await tag('uni1').click()
    if (baseline) await insert('block', { x: '2' })
    else {
      await button('Create feature').click()
      await menu('geom.block').click()
      await page.locator('#cad-x').fill('2')
      await edit('Add feature')
    }
    const independent = tag('blk2')
    await independent.press('Alt+ArrowUp')
    if (!baseline) await saved()
    await shot('order')
    check(
      (await independent.getAttribute('draggable')) === String(!baseline),
      baseline ? 'Reproduced disabled tree drag' : 'Primary tree drag available',
    )
    if (!baseline) {
      await inspectTree('History')
      assert.deepEqual(
        await page
          .locator('[data-tag][draggable=true]')
          .evaluateAll((nodes) => nodes.map((n) => n.dataset.tag)),
        ['blk1', 'cyl1', 'blk2', 'uni1'],
      )
      await inspectTree('Composition')
      assert.equal(await tag('uni1').getAttribute('aria-expanded'), 'true')
      assert.equal(await tag('blk1').getAttribute('draggable'), 'false')
      for (const cls of ['.top', '.menu', '.toolbar']) {
        const fits = await page
          .locator(cls)
          .first()
          .evaluate((el) => el.scrollWidth <= el.clientWidth + 1)
        check(fits, cls + ' fits at ' + report.dpr + 'x')
      }
    }
    await independent.click()
    await tag('uni1').click({ modifiers: ['Control'] })
    assert.equal(await page.locator('.modelRow[data-active=true]').count(), 2)
    await tag('uni1').press('Delete')
    await settle()
    await shot('delete')
    check(
      (await page.getByRole('dialog').count()) === Number(!baseline),
      baseline ? 'Reproduced missing group review' : 'Group confirmation available',
    )
    if (!baseline) {
      await page.keyboard.press('Escape')
      await tag('uni1').press('Delete')
      await edit('Delete 2 features')
      assert.equal(await independent.count(), 0)
      await edit('Undo')
      await independent.waitFor()
    }
  } else if (process.env.STUDIO_CASE === 'tree') {
    assert.equal(await page.locator('.treeShell[data-mode]').getAttribute('data-mode'), 'Composition')
    await insert('block')
    await button('Component').click()
    await edit('3D component')
    const original = await tag('comp2').getAttribute('data-id')
    await tag('comp2').press('Delete')
    await shot('delete-component')
    await page.keyboard.press('Escape')
    await tag('comp2').click({ button: 'right' })
    await menu('delete').click()
    await page.getByRole('dialog').getByText('Delete component', { exact: true }).click()
    await saved()
    assert.equal(await tag('comp2').count(), 0)
    await edit('Undo')
    assert.equal(await tag('comp2').getAttribute('data-id'), original)
    await tag('comp1').press('Delete')
    await page.getByText('Component is in use').waitFor()
    await page.keyboard.press('Escape')
    check(true, 'Cancel, confirm, restore empty component and protect populated one')
    await tag('blk1').click()
    await inspectTree('History')
    const placement = page.getByLabel('Move Properties', { exact: true })
    report.widths = []
    for (const mode of ['docked', 'float', 'grow']) {
      if (mode !== 'docked') await placement.selectOption(mode)
      await page.waitForTimeout(400)
      report.widths.push(
        await page
          .locator('.cadActions')
          .evaluate((e) => [
            e.clientWidth,
            ...[...e.querySelectorAll('button')].map((b) => [b.innerText, b.clientWidth, b.scrollWidth]),
          ]),
      )
      await shot(mode)
    }
    console.log(report.widths)
    await placement.selectOption('home')

    for (const [, ...items] of report.widths)
      for (const [, width, scroll] of items) assert.ok(scroll <= width + 1)
    check(true, 'Toolbar buttons fit at all sampled panel widths')
    await inspectTree('Composition')
    await insert('cylinder', { x: '0.5', y: '0.5', r: '0.2', z: '-1', h: '3' })
    await insert('block', { x: '1.6' })
    await tag('blk1').click()
    await tag('blk2').click({ modifiers: ['Shift'] })
    const selected = () => page.locator('.modelRow[data-active=true]').count()
    assert.equal(await selected(), 3)
    await tag('blk2').click({ modifiers: ['Control'] })
    assert.equal(await selected(), 2)
    await tag('comp2').click({ modifiers: ['Control'] })
    assert.equal(await selected(), 2)
    await page.keyboard.press('Escape')
    assert.equal(await page.locator('.chosenFeatures').count(), 0)
    await tag('blk1').click()
    await tag('blk1').press('Shift+ArrowDown')
    assert.equal(await selected(), 2)
    const op = async (kind) => page.locator('.chosenFeatures [data-command="geom.' + kind + '"]').click()
    await shot('multiple')
    await op('difference')
    await button('Keep Block 1').waitFor()
    assert.ok(await button('Add feature').isDisabled())
    await shot('choose-base')
    await button('Keep Block 1').click()
    await edit('Add feature')
    check(true, 'Range, toggle, keyboard selection and reviewed base and tool')
    await tag('dif1').click()
    await tag('blk2').click({ modifiers: ['Control'] })
    await op('union')
    await edit('Add feature')
    await tag('uni1').press('ArrowLeft')
    await tag('blk1').waitFor({ state: 'hidden' })
    await tag('uni1').press('ArrowRight')
    await tag('blk1').dblclick()
    await page.locator('#cad-w').fill('1.1')
    await edit('Apply changes')
    await page.keyboard.press('F8')
    await built()
    await shot('nested')
    check(last.entities.domain.length === 2, 'Nested Boolean definitions edited through the logical tree')
    await showSection()
    await toggleGuide()
    await close()
    await settle()
    await shot('disconnected')
    report.cap = JSON.parse(await canvas.getAttribute('data-cap'))
    assert.equal(report.cap.areas.length, 2)
    check(
      Math.abs(report.cap.areas.reduce((a, b) => a + b, 0) - (2.1 - 0.04 * Math.PI)) < 0.003,
      'Disconnected through-hole section preserves material',
    )
    await inspectTree('History')
    const order = await page
      .locator('[data-tag][draggable=true]')
      .evaluateAll((nodes) => nodes.map((e) => e.dataset.tag))
    assert.deepEqual(order, ['blk1', 'cyl1', 'blk2', 'dif1', 'uni1'])
    await tag('blk1').press('Delete')
    await page.getByText('Feature is in use').waitFor()
    await page.keyboard.press('Escape')
    check(true, 'Chronological sequence and dependency protection remain intact')
  } else if (process.env.STUDIO_CASE === 'sections') {
    await insert('block')
    await page.keyboard.press('F8')
    await built()
    const cap = async (name, area, count = 1, tol = 1e-9) => {
      await settle()
      // GPU frames arrive asynchronously. Keep the same area and domain
      // assertions while waiting for the frame corresponding to the action.
      const rendered = await page.waitForFunction(
        ({ area, count, tol }) => {
          const result = JSON.parse(document.querySelector('canvas')?.dataset.cap || 'null')
          return result &&
            !result.fallback &&
            result.areas.length === count &&
            Math.abs(result.areas.reduce((sum, value) => sum + value, 0) - area) < tol
            ? result
            : false
        },
        { area, count, tol },
      )
      const result = await rendered.jsonValue()
      await rendered.dispose()
      console.log(name, result)
      await shot(name)
      report[name] = result
      check(true, name + ' · checked projected area and domain count')
    }
    await showSection()
    await toggleGuide()
    await close()
    await cap('block', 1)
    await button('XY').click()
    await settle()
    await button('Section view').click()
    await button('Invert clipping side').click()
    await close()
    await settle()
    await page.mouse.click(...(await screen([0.5, 0.5, 0.5])))
    await settle()
    await count(0)
    check(true, 'Material cap does not select a physical boundary')
    await button('Section view').click()
    await button('Invert clipping side').click()
    await close()
    await button('Iso').click()
    await insert('cylinder', { r: '0.32', x: '0.5', y: '0.5', z: '-0.4', h: '1.8' })
    await page.keyboard.press('F8')
    await built()
    report.domains = last.entities.domain
    report.faces = last.entities.boundary.map((f) => [f.number, f.up])
    report.objects = last.entities.object
    await button('Iso').click()
    check(
      last.entities.domain.length === 4 &&
        last.entities.boundary.length === 13 &&
        last.entities.boundary.filter((f) => f.up.length === 2).length === 3,
      'Four native domains with three shared interfaces',
    )
    await cap('overlap', 1, 2)
    const eyeOf = (t) => tag(t).locator('..').locator('.treeEye')
    await eyeOf('cyl1').click()
    await cap('block-only', 1, 2)
    await button('Section view').click()
    await button('Disable section').click()
    await close()
    await settle()
    await shot('hide')
    await eyeOf('cyl1').click()
    await eyeOf('blk1').click()
    await settle()
    await shot('cylinder-only')
    await showSection()
    await close()
    await cap('disk', Math.PI * 0.32 ** 2, 1, 0.0065)
    await eyeOf('blk1').click()
    await inspectTree('Bodies')
    await page.locator('.bodyRow button[title]').nth(2).click()
    await cap('annulus', 1 - Math.PI * 0.32 ** 2, 1, 0.0065)
    await page.locator('.bodyRow button[title]').nth(2).click()
    await cap('restored', 1, 2)
    assert.equal(report.builds.length, 2)
    await page.locator('.bodyRow button[title]').first().click()
    await cap('adjacent', Math.PI * 0.32 ** 2, 1, 0.0065)
    await page.locator('.bodyRow button[title]').first().click()
    await cap('restored-again', 1, 2)
  } else if (process.env.STUDIO_CASE === 'pipe') {
    await insert('cylinder', { r: '1', h: '2' })
    await insert('cylinder', { r: '0.5', h: '4', z: '-1' })
    await tag('cyl1').click()
    await tag('cyl2').press('Control+Space')
    await page.locator('.chosenFeatures [data-command="geom.difference"]').click()
    await button('Keep Cylinder 1').click()
    await edit('Add feature')
    await page.keyboard.press('F8')
    await built()
    await showSection()
    await toggleGuide()
    await close()
    await settle()
    const fill = async () => JSON.parse(await canvas.getAttribute('data-cap'))
    report.pipe = await fill()
    check(
      !report.pipe.fallback &&
        report.pipe.areas.length === 1 &&
        Math.abs(report.pipe.areas[0] - 0.75 * Math.PI) < 0.02 * 0.75 * Math.PI,
      'Annular display agrees with analytical material area within 2%',
    )
    check(
      Math.abs(last.entities.domain[0].measure - 1.5 * Math.PI) < 1e-10,
      'Native hollow cylinder volume',
    )
    await shot('pipe')
    await button('Section view').click()
    await page.getByLabel('Cut surface').selectOption('open')
    await settle()
    assert.equal(await canvas.getAttribute('data-cap'), null)
    await shot('open')
    await page.getByLabel('Cut surface').selectOption('filled')
    await button('Invert clipping side').click()
    await close()
    await button('XY').click()
    await settle()
    const inverted = await fill()
    check(
      Math.abs(inverted.areas[0] - report.pipe.areas[0]) < 1e-10,
      'Inversion preserves material occupancy',
    )
    await shot('pipe-top')
    const center = await pixel()
    assert.deepEqual(center, [234, 239, 244, 255])
    await button('Section view').click()
    await button('Disable section').click()
    await close()
    await insert('block', { x: '-1', y: '-1', z: '0', w: '1', d: '2', h: '2' })
    await tag('dif1').click()
    await tag('blk1').click({ modifiers: ['Control'] })
    await page.locator('.chosenFeatures [data-command="geom.intersection"]').click()
    await edit('Add feature')
    await tag('int1').press('ArrowLeft')
    await tag('cyl1').waitFor({ state: 'hidden' })
    await tag('int1').press('ArrowRight')
    await page.keyboard.press('F8')
    await built()
    check(
      Math.abs(last.entities.domain[0].measure - 0.75 * Math.PI) < 1e-10,
      'Nested Intersection consumes pipe and block and leaves a half pipe',
    )
    await shot('intersection')
  } else if (process.env.STUDIO_TEST_STEP) {
    await tag('geom1').click()
    await page.locator('#cad-unit').selectOption('mm')
    await edit('Apply changes')
    await page.locator('[data-kind="geom.import"]').click()
    await page.locator('#cad-file').setInputFiles(process.env.STUDIO_TEST_STEP)
    const source = page.locator('.cadField .sourceId')
    await source.locator('summary').filter({ hasText: 'Source asset' }).click()
    await source
      .locator('code')
      .filter({ hasText: /^[0-9a-f]{64}[.]step$/ })
      .waitFor()
    await edit('Add feature')
    const imp = tag('imp1'),
      key = await imp.getAttribute('data-id')
    await page.getByLabel('Build mode').selectOption('auto')
    await page.keyboard.press('F8')
    await built()
    const before = last
    assert.equal(before.entities.boundary.length, 12)
    await showSection()
    await toggleGuide()
    await close()
    await button('XY').click()
    await settle()
    await button('Section view').click()
    await button('Invert clipping side').click()
    await settle()
    report.cap = JSON.parse(await canvas.getAttribute('data-cap'))
    check(
      report.cap.areas.length === 1 && Math.abs(report.cap.areas[0] - 96e-6) < 1e-12,
      '10 mm STEP cube section excludes 2 mm cavity',
    )
    await shot('cavity')
    await close()
    await page.mouse.click(...(await screen([0.005, 0.005, 0.004])))
    await count(1)
    const inner = last.entities.boundary.find(
      (e) => Math.abs(e.bounds[2] - 4) < 1e-5 && Math.abs(e.bounds[5] - 4) < 1e-5,
    )
    await button('Camera views').click()
    await button('Normal to face').click()
    await settle()
    await close()
    await page.locator('[title="Selection inspector"]').click()
    await page
      .locator('.cadMeasure b')
      .filter({ hasText: 'boundary ' + inner.number })
      .waitFor()
    await shot('internal')
    await page.locator('.mainCommands').getByText('View', { exact: true }).click()
    await menu('measure').click()
    await page.getByText(/Area 4 mm²/).waitFor()
    check(true, 'Normal to planar face and native area converted to square millimetres')
    check(true, 'Pick original native inner STEP face through open section')
    await eye.click()
    await settle()
    assert.deepEqual(await pixel(), [234, 239, 244, 255])
    await eye.click()
    await imp.press('Delete')
    await edit('Delete feature')
    await page.locator('.cadStart').waitFor()
    await edit('Undo')
    await built()
    check(
      (await imp.getAttribute('data-id')) === key &&
        before.topology === last.topology &&
        before.imports[0].asset === last.imports[0].asset,
      'Import delete, empty sequence and automatic undo recover asset, topology and feature identity',
    )
  } else {
    await insert('block')
    const block = tag('blk1')
    await page.keyboard.press('F8')
    await built()
    await block.click()
    await page.locator('canvas[data-highlights="6"]').waitFor()
    await shot('properties')
    const cam = await canvas.getAttribute('data-camera')
    await eye.click()
    await settle()
    await shot('hidden')
    report.hidden = await pixel()
    for (let retry = 0; retry < 15 && report.hidden.join() !== '234,239,244,255'; retry++) {
      await settle()
      report.hidden = await pixel()
    }
    assert.deepEqual(report.hidden, [234, 239, 244, 255])
    await block.press('Space')
    await settle()
    let visible = await pixel()
    for (let retry = 0; retry < 15 && visible.join() === report.hidden.join(); retry++) {
      await settle()
      visible = await pixel()
    }
    assert.notDeepEqual(visible, report.hidden)
    check(
      cam === (await canvas.getAttribute('data-camera')) && last.revision === revision,
      'Opaque background, Space restores geometry with the same camera and revision',
    )
    await page.getByLabel('Build mode').selectOption('auto')
    await insert('sphere', { x: '3' })
    await built()
    await edit('Undo')
    await built()
    await shot('undo')
    check(
      last.entities.domain.length === 1 && report.builds.length === 3,
      'Undo automatically restores one block in exactly one build',
    )
    await page.getByLabel('Build mode').selectOption('manual')
    await insert('cylinder', { x: '0.5', y: '0.5', r: '0.2', z: '-1', h: '3' })
    await insert('difference', {}, ['blk1', 'cyl1'])
    await edit('Undo')
    await page.getByText('Historical view · rebuild to pick current entities').waitFor()
    check(report.builds.length === 3, 'Manual undo is historical until rebuild')
    await tag('dif1').waitFor({ state: 'detached' })
    await tag('cyl1').waitFor()
    await edit('Redo')
    await tag('dif1').waitFor()
    await page.keyboard.press('F8')
    await built()
    const hole = last
    check(
      hole.entities.boundary.length === 7 &&
        Math.abs(hole.entities.domain[0].measure - (1 - Math.PI * 0.04)) < 1e-10,
      'Redo restores the verified through-hole',
    )
    assert.equal(await page.locator('.treeShell[data-mode]').getAttribute('data-mode'), 'Composition')
    await page.locator('.modelRow small').filter({ hasText: 'Tool' }).waitFor()
    assert.equal(await block.getAttribute('draggable'), 'false')
    await block.press('Delete')
    await page.getByText('Feature is in use').waitFor()
    await shot('references')
    await page.keyboard.press('Escape')
    await tag('dif1').press('ArrowLeft')
    await block.waitFor({ state: 'hidden' })
    await tag('dif1').press('ArrowRight')
    await block.waitFor()
    await showSection()
    await page.locator('.lensPanel').getByText('YZ', { exact: true }).click()
    const handle = button('Drag section vertically')
    const h = await handle.boundingBox()
    await page.mouse.move(h.x + h.width / 2, h.y + h.height / 2)
    await page.mouse.down()
    await page.mouse.move(h.x + h.width / 2, h.y - 22, { steps: 5 })
    await page.mouse.up()
    check(
      Number(await canvas.getAttribute('data-section')) > 0.5,
      'Vertical handle drag moves the section plane',
    )
    const input = page.getByLabel('Section offset')
    await input.fill('0.45')
    await input.press('Enter')
    await settle()
    await shot('hole')
    await toggleGuide()
    await settle()
    const first = await pixel()
    await button('Invert clipping side').click()
    await settle()
    await shot('inverted')
    const after = await pixel()
    report.sectionPixels = [first, after]
    assert.notDeepEqual(first, after)
    const elapsed = performance.now()
    const slider = page.getByLabel('Section position')
    for (let i = 0; i < 10; i++) await slider.press('ArrowRight')
    report.sliderInputMs = performance.now() - elapsed
    await settle()
    report.sliderLastFrameMs = Number(await canvas.getAttribute('data-render-ms'))
    check(
      report.builds.length === 4 && report.transfers === 4,
      'Section movement and inversion without a build or transfer',
    )
    await close()
    await button('Camera views').click()
    await page.getByLabel('View name').fill('Cut')
    await button('Save view').click()
    const savedCamera = await canvas.getAttribute('data-camera')
    await button('−Z').click()
    await settle()
    assert.notEqual(savedCamera, await canvas.getAttribute('data-camera'))
    await button('Cut · r9').click()
    await settle()
    assert.equal(savedCamera, await canvas.getAttribute('data-camera'))
    await close()
    await inspectTree('Bodies')
    await page.getByLabel('Opacity · Body 1').selectOption('40')
    await settle()
    await shot('opacity')
    const offset = await canvas.getAttribute('data-section')
    await page.evaluate(() => window.workerLog[0].postMessage({ lose: true }))
    await button('Rebuild view').click()
    await built()
    check(
      (await page.getByLabel('Opacity · Body 1').inputValue()) === '40' &&
        offset === (await canvas.getAttribute('data-section')) &&
        savedCamera === (await canvas.getAttribute('data-camera')) &&
        hole.build === last.build,
      'Camera bookmark, opacity and section survive context recovery',
    )
    await inspectTree('History')
    await button('Component').click()
    await edit('3D component')
    async function transfer(t, mode) {
      await tag(t).click({ button: 'right' })
      await menu('transfer').click()
      await page.getByRole('dialog').waitFor()
      await shot(mode)
      await edit(mode + ' definition')
    }
    await transfer('blk1', 'Copy')
    const copy = tag('blk2'),
      copyId = await copy.getAttribute('data-id')
    await copy.dblclick()
    await page.locator('#cad-x').fill('1.6')
    await edit('Apply changes')
    await transfer('blk2', 'Move')
    await edit('Undo')
    check(
      copyId === (await copy.getAttribute('data-id')),
      'Independent definition copy and move, undo retains copy ID',
    )
    await button('Build together').click()
    await built()
    const sent = report.transfers
    await button('Camera views').click()
    const selector = page.getByLabel('Active component')
    await selector.selectOption(await tag('comp1').getAttribute('data-id'))
    await settle()
    await page.locator('.caption').filter({ hasText: 'Component 1 · active' }).waitFor()
    await shot('combined')
    await page.locator('.lensPanel input[type=checkbox]').click()
    await settle()
    await shot('single')
    await page.locator('.lensPanel input[type=checkbox]').click()
    await selector.selectOption(await tag('comp2').getAttribute('data-id'))
    await settle()
    await page.locator('.caption').filter({ hasText: 'Component 2 · active' }).waitFor()
    await close()
    check(sent === report.transfers, 'Activate and hide independent component layers without new transfers')
    const target = await screen([2.05, 0.5, 0])
    const beforeHover = await canvas.boundingBox()
    await page.mouse.move(...target)
    await page.locator('.cadHint').waitFor()
    assert.deepEqual(await canvas.boundingBox(), beforeHover, 'Hover must not move the selectable face')
    await page.mouse.click(...target)
    await count(1)
    await page.locator('.modelRow[data-linked=true] [data-tag=blk2]').waitFor()
    await shot('picked')
    await canvas.press('Space')
    await button('Camera views').click()
    for (const component of ['comp1', 'comp2']) {
      await selector.selectOption(await tag(component).getAttribute('data-id'))
      await settle()
    }
    await close()
    await page.locator('[title="Selection inspector"]').click()
    check(
      !(await button('Show all').isDisabled()),
      'Partial visibility survives two active component changes',
    )
    await button('Show all').click()
    await showSection()
    await close()
    await settle()
    await shot('combined-section')
    check(
      report.transfers === sent && report.builds.length === 6,
      'Two component section remains display-only',
    )
    await page.reload()
    await saved(false)
    await tag('blk2').waitFor()
    assert.equal(copyId, await copy.getAttribute('data-id'))
    await tag('geom1').click()
    await button('Build together').click()
    await built()
    await button('Camera views').click()
    await button('Cut · r9').click()
    await settle()
    check(
      offset === (await canvas.getAttribute('data-section')),
      'Reopened combined model and restored saved section',
    )
  }
  assert.deepEqual(report.errors, [])
} catch (e) {
  if (page && !page.isClosed()) {
    await page.screenshot({ path: join(out, 'failure.png') })
    console.log(await page.locator('footer').allInnerTexts())
  }
  throw e
} finally {
  writeFileSync(join(out, 'viewport.json'), JSON.stringify(report, null, 2) + '\n')
  await browser?.close()
  host.close()
}
