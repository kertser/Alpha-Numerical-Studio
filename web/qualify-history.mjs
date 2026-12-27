// Drive only visible Studio controls. Project native coordinates into the real canvas at each DPI.
import { chromium } from 'playwright'
import { mkdirSync, existsSync, writeFileSync } from 'node:fs'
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
  const mode = (m) => page.locator('canvas[data-tool="' + m + '"]').waitFor()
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
  await page.goto(host.origin)
  await saved(false)
  report.dpr = await page.evaluate(() => devicePixelRatio)
  assert.equal(report.dpr, +scale)
  await edit('3D component')
  await insert('block')
  const block = tag('blk1'),
    id = await block.getAttribute('data-id')
  await page.keyboard.press('F8')
  await page.locator('footer .taskStrip').waitFor()
  report.activities.push(await page.locator('footer .taskStrip').innerText())
  await shot('activity')
  await page.locator('.caption').filter({ hasText: 'r3 ' }).waitFor({ timeout: 100000 })
  await page.locator('canvas[data-camera]').waitFor()
  await block.click()
  await page.locator('canvas[data-highlights="6"]').waitFor()
  check(true, 'Tree selection highlights the six native boundaries')
  await block.press('Space')
  await page.locator('.treeEye[title^=Show]').waitFor()
  await block.press('Space')
  await page.locator('.treeEye[title^=Hide]').waitFor()
  await saved(false)
  check(true, 'Space hides and restores the body without an edit')
  const level = page.getByLabel('Pick level', { exact: true })
  for (const [kind, point] of [
    ['boundary', [0.45, 0.5, 0]],
    ['edge', [0.5, 0, 0]],
    ['point', [0, 0, 0]],
  ]) {
    await level.selectOption(kind)
    await mode(kind)
    await page.waitForTimeout(450)
    const p = await screen(point)
    await page.bringToFront()
    if (kind !== 'boundary') p[1] += 4
    await page.mouse.move(p[0] + 4, p[1])
    await page.mouse.move(...p)
    await page.locator('.cadHint').filter({ hasText: kind }).waitFor()
    if (kind === 'edge') await shot('hover')
    await page.mouse.click(...p)
    await count(1)
    await page.locator('canvas[data-highlights="1"]').waitFor()
    await page.locator('.modelRow[data-linked=true] [data-tag=blk1]').waitFor()
    check(
      (await canvas.evaluate((c) => getComputedStyle(c).cursor)).includes('9 9'),
      kind + ' hover, cursor hotspot and committed visual pick',
    )
    await shot(kind)
  }
  const p = await screen([1, 0, 0])
  for (const [mod, n] of [
    ['Shift', 2],
    ['Control', 1],
  ]) {
    await page.keyboard.down(mod)
    await page.mouse.click(...p)
    await page.keyboard.up(mod)
    await count(n)
  }
  check(true, 'Shift adds a vertex and Ctrl toggles it')
  await button('Measure distance').click()
  await mode('measure')
  await page.mouse.click(...(await screen([0, 0, 0])))
  await count(1)
  await page.mouse.click(...p)
  await page.getByText(/Distance · 1(\.0+)? m/).waitFor()
  await shot('distance')
  await button('Measure distance').click()
  await level.selectOption('object')
  await page.mouse.click(...(await screen([0.45, 0.5, 0])))
  await count(1)
  await canvas.click({ button: 'right' })
  await menu('reveal').click()
  await page.locator('[data-tag=blk1]:focus').waitFor()
  await canvas.click({ button: 'right' })
  await shot('viewport')
  const initialCamera = await canvas.getAttribute('data-camera')
  await menu('zoom-picked').click()
  await page.waitForFunction((c) => document.querySelector('canvas').dataset.camera !== c, initialCamera)
  check(true, 'Object pick, focus owner and zoom to selection')
  const box = await canvas.boundingBox()
  for (const [btn, m] of [
    ['left', 'rotate'],
    ['right', 'move'],
  ]) {
    await page.mouse.move(box.x + 100, box.y + 100)
    await page.mouse.down({ button: btn })
    await page.mouse.move(box.x + 165, box.y + 155, { steps: 4 })
    await mode(m)
    await page.mouse.up({ button: btn })
    await count(1)
    assert.equal(await page.locator('.commandMenu').count(), 0)
  }
  await canvas.press('b')
  await mode('window')
  await page.mouse.move(box.x + 160, box.y + 150)
  await page.mouse.down()
  await page.mouse.move(box.x + 80, box.y + 210)
  await mode('crossing')
  await page.keyboard.press('Escape')
  await page.mouse.up()
  await mode('object')
  check(true, 'Orbit and pan keep selection, crossing drag cancelled with Escape')
  const placement = page.getByLabel('Move Properties', { exact: true })
  report.widths = []
  async function inspect(name) {
    const metrics = await page
      .locator('.cadForm')
      .evaluate((el) => ({ width: el.clientWidth, scroll: el.scrollWidth }))
    report.widths.push(metrics)
    await shot(name)
    assert.ok(metrics.scroll <= metrics.width + 1)
  }
  await inspect('docked')
  await placement.selectOption('float')
  await placement.selectOption('grow')
  await inspect('floating')
  await placement.selectOption('home')
  await block.dblclick()
  await page.locator('.cadInputs :focus').waitFor()
  const field = page.locator('#cad-w')
  await field.fill('10')
  await field.press('Home')
  await field.press('Delete')
  assert.equal(await page.locator('dialog').count(), 0)
  await button('Reset').click()
  await block.press('Delete')
  await page.getByRole('dialog').waitFor()
  await shot('delete')
  await button('Cancel').click()
  assert.equal(await block.getAttribute('data-id'), id)
  await block.click({ button: 'right' })
  await menu('delete').click()
  await edit('Delete feature')
  assert.equal(await block.count(), 0)
  await edit('Undo')
  assert.equal(await block.getAttribute('data-id'), id)
  check(true, 'Double click edits, text Delete safe, cancel, menu delete and undo restore identity')
  await block.press('F2')
  const label = page.getByLabel('Feature name')
  await label.fill('Plate')
  await label.press('Enter')
  await saved()
  await block.filter({ hasText: 'Plate' }).waitFor()
  for (const op of ['disable', 'enable', 'duplicate']) {
    await block.click({ button: 'right' })
    await menu(op).click()
    await saved()
    if (op !== 'duplicate') assert.equal((await block.innerText()).includes('(off)'), op === 'disable')
  }
  assert.notEqual(await tag('blk2').getAttribute('data-id'), id)
  await tag('blk2').press('Delete')
  await edit('Delete feature')
  check(true, 'F2 rename, disable, enable, duplicate and Del confirmation')
  await insert('cylinder', { x: '0.5', y: '0.5', r: '0.2', z: '-1', h: '3' })
  await insert('sphere', { x: '4', r: '0.4' })
  const search = page.getByLabel('Find model node')
  await search.fill('Plate')
  assert.equal(await tag('cyl1').count(), 0)
  await block.waitFor()
  await search.press('Escape')
  await inspectTree('History')
  const order = () =>
    page.locator('[data-tag][draggable=true]').evaluateAll((nodes) => nodes.map((b) => b.dataset.tag))
  const old = await order()
  assert.equal(old.length, 3)
  const sphere = old[2]
  async function drag(from, to, invalid = false) {
    const a = await tag(from).boundingBox(),
      b = await tag(to).boundingBox()
    await page.mouse.move(a.x + 42, a.y + 13)
    await page.mouse.down()
    await page.mouse.move(b.x + 45, b.y + 6, { steps: 12 })
    await page.mouse.move(b.x + 47, b.y + 4)
    await page.locator('[data-drop=' + (invalid ? 'invalid' : 'before') + ']').waitFor()
    await shot(invalid ? 'forbidden' : 'insert')
    await page.mouse.up()
    await page.locator('.dropHint').waitFor({ state: 'hidden' })
    if (!invalid) await saved()
  }
  await drag(sphere, 'blk1')
  assert.deepEqual(await order(), [sphere, 'blk1', 'cyl1'])
  await edit('Undo')
  assert.deepEqual(await order(), old)
  await tag(sphere).press('Alt+ArrowUp')
  await saved()
  assert.deepEqual(await order(), ['blk1', sphere, 'cyl1'])
  await tag(sphere).click({ button: 'right' })
  await menu('later').click()
  await saved()
  assert.deepEqual(await order(), old)
  await drag(sphere, 'blk1')
  check(true, 'Filtered tree, atomic two-position drag, undo, keyboard and menu reorder')
  await insert('difference', {}, ['blk1', 'cyl1'])
  await page.getByText('Historical view · rebuild to pick current entities').waitFor()
  assert.ok(await button('Rectangle selection').isDisabled())
  await drag('dif1', 'cyl1', true)
  await saved(false)
  await block.press('Delete')
  await page.getByText('Feature is in use').waitFor()
  assert.equal(await button('Delete feature').count(), 0)
  await shot('protected')
  await page.keyboard.press('Escape')
  const ids = () => page.locator('[data-tag]').evaluateAll((nodes) => nodes.map((b) => b.dataset.id))
  const before = await ids()
  await page.reload()
  await saved(false)
  assert.deepEqual(await ids(), before)
  assert.deepEqual(await order(), [sphere, 'blk1', 'cyl1', 'dif1'])
  check(true, 'Illegal drop and dependent deletion refused. Reload restores stable identities and order')
  assert.deepEqual(report.errors, [])
  report.revision = revision
} catch (e) {
  if (page && !page.isClosed()) {
    await page.screenshot({ path: join(out, 'failure.png') })
    console.log(await page.locator('footer').allInnerTexts())
  }
  throw e
} finally {
  writeFileSync(join(out, 'history.json'), JSON.stringify(report, null, 2) + '\n')
  await browser?.close()
  host.close()
}
