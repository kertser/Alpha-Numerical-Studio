// Drive the same visible controls on local and SSH projects. Observe native replies for independent checks.
import { chromium } from 'playwright'
import { mkdirSync, existsSync, writeFileSync, readFileSync } from 'node:fs'
import { once } from 'node:events'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { start, localPage } from './launch.mjs'
import { tunnel } from './remote.mjs'
import { projectPoints } from './src/selection.ts'

const [root, out, server, checkout] = process.argv.slice(2)
if (!root || !out || (!server && existsSync(root)))
  throw Error('Provide a new disposable CAD project and output directory')
mkdirSync(out, { recursive: true })
const results = { forwarded: !!server, software: true, checks: [], builds: [], transfer: [], errors: [] }
function check(ok, label) {
  assert.ok(ok, label)
  results.checks.push(label)
  console.log(label)
}
let revision = 1,
  previous
// Exact box minus a cylinder spanning both end faces. Absolute error below 1e-10 m³ is stricter here than protocol B.
function verify(build, width) {
  const { entities: e } = build
  check(
    build.final &&
      e.domain.length === 1 &&
      e.boundary.length === 7 &&
      Math.abs(e.domain[0].measure - (width - Math.PI * 0.04)) < 1e-10,
    'Through-hole volume and topology at r' + build.revision,
  )
}
for (const reopen of [false, true]) {
  const host = server
    ? await tunnel(server, checkout, root)
    : await start(reopen ? [root] : [root, '--cad'])
  let browser, page, build
  try {
    browser = await chromium.launch({
      headless: process.env.STUDIO_HEADLESS === '1',
      chromiumSandbox: true,
      args: ['--use-angle=swiftshader'],
    })
    results.browser = browser.version()
    page = await localPage(browser, host, { software: true, viewport: { width: 1536, height: 990 } })
    page.setDefaultTimeout(20000)
    page.on('pageerror', (e) => results.errors.push(e.message))
    page.on('response', async (r) => {
      if (!r.ok() || !r.url().endsWith('/v1/command')) return
      const { op } = r.request().postDataJSON()
      if (!['construct', 'scene'].includes(op)) return
      await r.finished()
      const t = r.request().timing(),
        ms = t.responseEnd - t.requestStart
      if (op === 'construct') {
        build = await r.json()
        results.builds.push({
          revision: build.revision,
          final: build.final,
          kernel: build.kernel,
          ms,
          topology: build.topology,
          volume: build.entities.domain.map((x) => x.measure),
          mapping: build.mappings.Part,
        })
      } else results.transfer.push({ ms, bytes: (await r.request().sizes()).responseBodySize })
    })
    const click = (name) => page.getByRole('button', { name, exact: true }).first().click()
    const tag = (name) => page.locator('[data-tag="' + name + '"]')
    const cmd = (name) => page.locator('[data-command="' + name + '"]')
    const field = (name) => page.locator('#cad-' + name)
    const footer = (text) => page.locator('footer').filter({ hasText: text }).waitFor({ timeout: 60000 })
    const shot = (name) => page.screenshot({ path: join(out, name + '.png') })
    const edit = async (name) => {
      await click(name)
      await footer('r' + ++revision + ' saved')
    }
    const built = async () => {
      await footer('Viewing r' + revision)
      await page
        .locator('.caption')
        .filter({ hasText: 'r' + revision + ' ' })
        .waitFor({ timeout: 90000 })
      assert.equal(build.revision, revision)
    }
    await page.goto(host.origin)
    await footer(server ? 'Remote · SSH' : 'Local')
    if (reopen) {
      await footer('r' + revision + ' saved')
      await tag('geom1').waitFor()
      check(
        (await tag('geom1').getAttribute('aria-expanded')) === 'false' &&
          (await page.getByLabel('Build mode').inputValue()) === 'auto',
        'Expansion state and build mode survive restart',
      )
      await page.keyboard.press('F8')
      await built()
      verify(build, 3)
      check(
        build.topology === previous.topology &&
          build.component === previous.component &&
          build.project === previous.project &&
          JSON.stringify(build.entities) === JSON.stringify(previous.entities),
        'Reopen preserves project, component, topology, signatures and membership',
      )
      assert.deepEqual(build.mappings, previous.mappings)
      await page.locator('.menu [data-command=selection]').click()
      await click('Part · r6')
      await page.getByText(/Provisional selection · 1/).waitFor()
      check(true, 'Saved assignment resolves after closing and reopening')
      await shot('reopen')
    } else {
      await edit('3D component')
      await tag('param').click()
      await click('Add parameter')
      assert.equal(await page.locator(':focus').getAttribute('id'), 'p-name-0')
      for (const [i, row] of [
        ['period', '1[s]', 'Cycle time'],
        ['width', '2[m]', 'Plate width'],
        ['bore', '0.2[m]', 'Through-hole radius'],
        ['depth', '1[m]', 'Block depth'],
      ].entries()) {
        const [name, expr, descr] = row
        await page.locator('#p-name-' + i).fill(name)
        const expression = page.locator('#p-expr-' + i)
        await expression.fill(expr)
        assert.equal(await expression.inputValue(), expr)
        const d = page.locator('#p-descr-' + i)
        await d.fill(descr)
        if (i < 3) {
          await d.press('Enter')
          assert.equal(await page.locator(':focus').getAttribute('id'), 'p-name-' + (i + 1))
        }
      }
      await page.locator('.paramGrid td[title="0.2"]').waitFor()
      await page.locator('#p-name-3').fill('width')
      await page.getByText('Each name must be unique.', { exact: false }).first().waitFor()
      assert.equal(await page.getByRole('button', { name: 'Apply parameters' }).isDisabled(), true)
      await page.locator('#p-name-3').fill('depth')
      await page.getByLabel('Filter parameters').fill('through-hole')
      assert.equal(await page.locator('.paramGrid tbody tr:visible').count(), 1)
      await page.getByLabel('Filter parameters').fill('')
      await shot('parameters')
      const exporting = page.waitForEvent('download')
      await click('Export draft')
      const file = await (await exporting).path()
      assert.equal(JSON.parse(readFileSync(file, 'utf8'))[2].descr, 'Through-hole radius')
      await click('Remove row 3')
      await page.locator('#import-params').setInputFiles(file)
      await page.locator('.paramGrid td[title="0.2"]').waitFor()
      check(
        (await page.locator('#p-name-2').inputValue()) === 'bore',
        'Draft JSON round trip restores the removed row',
      )
      await edit('Apply parameters')
      await tag('param').click()
      await click('Apply parameters')
      await page.locator('.parameterSheet').waitFor({ state: 'hidden' })
      check(
        !(await page.locator('.cadToast').count()) &&
          (await page.locator('footer').innerText()).includes('r3 saved'),
        'No-change Apply closes quietly and keeps the revision',
      )
      await tag('geom1').click({ button: 'right' })
      await cmd('geom.block').waitFor()
      await shot('context')
      await cmd('geom.block').click()
      await field('w').fill('period')
      await page.locator('.invalid').filter({ hasText: 'Incompatible' }).waitFor()
      check(
        await page.getByRole('button', { name: 'Add feature' }).isDisabled(),
        'Incompatible time quantity blocks length entry',
      )
      await field('w').fill('1')
      await field('w').press('End')
      await field('w').press('Control+Space')
      const first = page.locator('.symbols [role=option]').first()
      await first.waitFor()
      check((await first.innerText()).includes('width'), 'Length symbol ranks above time')
      await shot('expression')
      await field('w').press('Enter')
      assert.equal(await field('w').inputValue(), 'width')
      const depth = field('d')
      await depth.fill('1')
      await depth.press('End')
      await depth.press('Control+Space')
      await page.locator('.symbols [role=option]').filter({ hasText: 'Block depth' }).click()
      assert.equal(await depth.inputValue(), 'depth')
      await depth.fill('2*(dep)')
      await depth.press('End')
      await depth.press('ArrowLeft')
      await depth.press('Control+Space')
      await depth.press('Enter')
      assert.equal(await depth.inputValue(), '2*(depth)')
      await depth.fill('depth*sq')
      await depth.press('Control+Space')
      await depth.press('Enter')
      assert.equal(await depth.inputValue(), 'depth*sqrt()')
      await depth.press('1')
      assert.equal(await depth.inputValue(), 'depth*sqrt(1)')
      await depth.fill('depth')
      await depth.press('Tab')
      check(true, 'Default replacement, token completion, parentheses and caret')
      await edit('Add feature')
      await tag('geom1').press('Shift+F10')
      await cmd('collapse').click()
      await tag('blk1').waitFor({ state: 'hidden' })
      await tag('geom1').press('ArrowRight')
      await tag('blk1').waitFor()
      await tag('geom1').press('Control+k')
      await page.locator('.commandMenu input').fill('cylinder')
      await cmd('geom.cylinder').waitFor()
      await page.locator('.commandMenu input').press('Enter')
      for (const [k, v] of Object.entries({ x: 'width/2', y: '0.5', r: 'bore', h: '3', z: '-1' }))
        await field(k).fill(v)
      await edit('Add feature')
      check(true, 'Context menu, keyboard tree navigation and command search')
      await page.keyboard.press('F7')
      await built()
      await page.locator('.mainCommands').getByText('Geometry').click()
      await cmd('geom.difference').click()
      await click('Pick base')
      const canvas = page.locator('canvas')
      async function pick(point) {
        const b = await canvas.boundingBox()
        const [x, y] = projectPoints(
          new Float64Array(point),
          JSON.parse(await canvas.getAttribute('data-camera')),
          b.width / b.height,
        )
        await page.mouse.click(b.x + x * b.width, b.y + y * b.height)
      }
      const base = page.locator('.operandBox.input .assigned').filter({ hasText: 'Block' })
      await pick([0.25, 0.4, 0.5])
      await base.waitFor()
      await click('Pick tools')
      await pick([1, 0.5, -0.6])
      await page.locator('.operandBox.tools .assigned').filter({ hasText: 'Cylinder' }).waitFor()
      await page.waitForTimeout(750)
      await shot('operands')
      check(results.builds.length === 1, 'Both operands picked on canvas without a second build')
      await base.getByText('Replace').click()
      await tag('cyl1').click()
      await page.locator('.cadToast').filter({ hasText: 'other group' }).waitFor()
      check(await base.isVisible(), 'Overlapping replacement refused')
      await click('Close message')
      await click('Remove Block 1')
      await click('Pick base')
      await tag('blk1').click()
      await base.waitFor()
      await click('Done picking')
      await edit('Add feature')
      await page.keyboard.press('F8')
      await built()
      verify(build, 2)
      await page.locator('.menu [data-command=selection]').click()
      await page.getByLabel('Entity level').selectOption('domain')
      await page.locator('.cadChips button').first().click()
      await page.getByLabel('Selection name').fill('Part')
      await edit('Save set')
      await page.getByLabel('Build mode').selectOption('auto')
      await tag('param').click()
      await page.locator('#p-expr-1').fill('3[m]')
      await edit('Apply parameters')
      await built()
      verify(build, 3)
      check(
        build.mappings.Part[0].status === 'remapped' && build.mappings.Part[0].number === 1,
        'Assisted build remaps the unique domain',
      )
      await tag('blk1').click()
      await field('w').fill('-1')
      await edit('Apply changes')
      await footer('Last valid build r8')
      await page.locator('.cadToast').filter({ hasText: 'size must be positive' }).waitFor()
      await shot('recovery')
      check(build.revision === 8, 'Invalid native build preserves r8')
      await edit('Undo')
      await built()
      verify(build, 3)
      previous = build
      await shot('result')
      await page.locator('.mainCommands').getByText('Project').click()
      const png = page.waitForEvent('download')
      await cmd('image').click()
      check(
        readFileSync(await (await png).path())
          .subarray(0, 8)
          .toString('hex') === '89504e470d0a1a0a',
        'Project menu exports the active viewport PNG',
      )
      await tag('geom1').press('ArrowLeft')
      await tag('blk1').waitFor({ state: 'hidden' })
      await page.waitForTimeout(700)
    }
  } catch (e) {
    if (page) {
      console.log((await page.locator('body').innerText()).slice(0, 1800))
      await page.screenshot({ path: join(out, 'failed-ux.png') })
    }
    throw e
  } finally {
    await browser?.close()
    host.close()
    if (host.child.exitCode === null && !host.child.signalCode) await once(host.child, 'exit')
  }
}
assert.deepEqual(results.errors, [])
writeFileSync(join(out, 'interaction.json'), JSON.stringify(results, null, 2) + '\n')
